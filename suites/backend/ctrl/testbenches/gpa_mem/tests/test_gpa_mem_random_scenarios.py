#coding=utf8
"""Constrained-random real-DUT scenario nodes for GPAMem.

Stage 17 (generate_random_test_cases) adds this module.  It does not replace the
directed scenario tests and does not rerun their full selection; it only adds
bounded random-space nodes that are executed through the stable transaction API
over the same real native DUT.

Why these scenarios and not the rest
------------------------------------
The GPAMem storage/offset/bank space is genuinely large (64 entries x 2**57
values, and 64 pointer x 32 offset x 2 isRVC read combinations).  The directed
tests pin the distinguishing boundary and structural samples.  This module adds
seeded random samples only for the scenarios whose oracle is a pure function of
fixed payload plus accepted write history / independent Python arithmetic:

    test_random_write_ledger_payloads      SC-WRITE-ACCEPT-BOUNDARY,
                                           SC-WRITE-COMMIT-LEDGER
    test_random_write_overwrite_order      SC-WRITE-ORDER-OVERWRITE
    test_random_offset_matrix              SC-OFFSET-FORMULA-MATRIX
    test_random_bank_entry_decode          SC-BANK-ENTRY-BOUNDARY
    test_random_read_pointer_boundary      SC-READ-ACCEPT-PTR-BOUNDARY
    test_random_read_back_to_back          SC-READ-SINGLE-BACKTOBACK

Structural or timing scenarios (bypass hit/miss, bank parallel read/write, idle
lengths/hold, all reset windows, write-no-response, underflow wrap) are left to
their directed tests: their stimulus is a small or exact timing/structure set,
so random data/addresses add no discriminating coverage.  Deferred and
out-of-domain scenarios have no independent expected value at all.

Seed wiring (honest scope)
--------------------------
The module-local autouse fixture reads the actual RunToffee seed from
--toffee_ut_seed, calls the native xspcomm seed entry xspcomm.XSeed(seed) and
appends ("toffee_ut_seed", seed) to the node's user properties so the run's case
record declares the seed it used.  GPAMem RTL is deterministic and contains no
$random; therefore the native seed call is a real native-xspcomm call but has no
RTL-visible multi-seed effect.  The random test value is the Python
random.Random stimulus stream derived from that same seed, which is reproducible
across runs.  No behavioural randomness or coverage claim is made beyond that.

Every expected value comes from the fixed request payload, the recorded write
history / an independent shadow dict, or independent Python arithmetic.  A test
never reads a DUT response to build its own expected value, never touches a pin
directly, never starts an Execution and never weakens an existing directed
assertion.  A green random node proves only that its sampled legal inputs were
accepted and compared correctly in this run; it is not full DUT acceptance and
not coverage credit.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.gpa_mem.env import (
    STATUS_COMMITTED,
    STATUS_COMPLETED,
    STATUS_OFFERED,
    STATUS_OPEN,
    ReadObservation,
)

pytestmark = pytest.mark.random

MASK56 = (1 << 56) - 1


@pytest.fixture(autouse=True)
def random_seed(request):
    """Apply the actual run seed to xspcomm and declare it on this node."""
    seed = request.config.getoption("toffee_ut_seed")
    assert isinstance(seed, int) and seed >= 0
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
    xspcomm = _ucv_load_xspcomm('gpa_mem')

    # Real native-xspcomm seed entry.  It returns None and exposes no getter;
    # GPAMem RTL has no $random, so no RTL-visible effect is claimed.
    assert xspcomm.XSeed(seed) is None
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


def _rng(seed, name):
    """Deterministic per-test stream derived from the run seed."""
    return random.Random("%d:%s" % (seed, name))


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
    record = await agent.issue_write(uid=uid, addr=addr, data=data, flag=flag)
    await agent.accept_write(record)
    await agent.write_completion(record)
    assert record.status == STATUS_COMMITTED
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_observe(agent, uid, ptr, offset, is_rvc):
    record = await agent.issue_read(uid=uid, ptr=ptr, offset=offset, is_rvc=is_rvc)
    await agent.accept_read(record)
    await agent.read_response(record)
    assert record.completed_cycle == record.accepted_cycle + 1
    return record


async def _read_and_settle(agent, uid, ptr, offset, is_rvc):
    record = await _read_and_observe(agent, uid, ptr, offset, is_rvc)
    assert record.status == STATUS_COMPLETED
    return record



# ---------------------------------------------------------------------------
# SC-WRITE-ACCEPT-BOUNDARY + SC-WRITE-COMMIT-LEDGER
# Random payloads/addresses on adjacent write edges, one T+2 normal read per
# accepted write against an independent shadow dict, and one unwritten control.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-WRITE-ACCEPT-BOUNDARY")
@pytest.mark.scenario("SC-WRITE-COMMIT-LEDGER")
async def test_random_write_ledger_payloads(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "write-ledger")
    agent = gpamem_agent

    # Bank 0..3 representatives plus entry 0/63 keep the boundary obligation.
    boundary = [(0, 0), (63, 3), (16, 1), (32, 2)]
    used = {addr for addr, _bank in boundary}
    extras = []
    while len(extras) < 4:
        addr = rng.randrange(64)
        if addr in used:
            continue
        used.add(addr)
        extras.append((addr, addr >> 4))
    plan = boundary + extras

    shadow = {}
    records = []
    for addr, _bank in plan:
        data = rng.getrandbits(56)
        flag = rng.randrange(2)
        shadow[addr] = (data, flag)
        record = await agent.issue_write(
            uid="rnd-ledger-w%d" % addr, addr=addr, data=data, flag=flag
        )
        assert record.status == STATUS_OFFERED
        await agent.accept_write(record)
        records.append(record)

    # Accepted on adjacent rising edges with the pointer changed between them.
    for earlier, later in zip(records, records[1:]):
        assert later.accepted_cycle == earlier.accepted_cycle + 1
    assert {addr >> 4 for addr, _bank in boundary} == {0, 1, 2, 3}
    assert 0 in shadow and 63 in shadow

    await agent.write_completion(records[-1])
    capture = {}
    for record in records:
        assert record.status == STATUS_COMMITTED
        assert record.completed_cycle == record.accepted_cycle + 1
        capture[record.request.addr] = record.accepted_cycle

    for addr, (data, flag) in shadow.items():
        read = await _read_and_settle(agent, "rnd-ledger-r%d" % addr, addr, 1, 0)
        assert read.accepted_cycle >= capture[addr] + 2
        expected = _expected(data, flag, 1, 0)
        assert read.expected == expected
        assert read.observed == expected

    # Unwritten control: must stay OPEN, never inherit another entry's payload.
    unwritten = next(addr for addr in range(64) if addr not in shadow)
    control = await _read_and_observe(
        agent, "rnd-ledger-r-unwritten", unwritten, 1, 0
    )
    assert control.status == STATUS_OPEN
    assert control.expected is None

    await _finish_and_check(
        agent, writes=len(plan), reads=len(plan) + 1, open_reads=1
    )


# ---------------------------------------------------------------------------
# SC-WRITE-ORDER-OVERWRITE
# Two random-payload writes to X on adjacent edges, one to Y; the later X wins
# and the superseded X value must not appear.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-WRITE-ORDER-OVERWRITE")
async def test_random_write_overwrite_order(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "overwrite")
    agent = gpamem_agent

    x_addr = rng.randrange(64)
    y_addr = rng.randrange(64)
    while y_addr == x_addr:
        y_addr = rng.randrange(64)

    initial_x = rng.getrandbits(56)
    initial_y = rng.getrandbits(56)
    data_a = rng.getrandbits(56)
    data_b = rng.getrandbits(56)
    while data_b == data_a:
        data_b = rng.getrandbits(56)
    data_c = rng.getrandbits(56)
    flag_a = rng.randrange(2)
    flag_b = 1 - flag_a
    flag_c = rng.randrange(2)

    await _write_and_commit(agent, "rnd-order-w-x-init", x_addr, initial_x, 0)
    await _write_and_commit(agent, "rnd-order-w-y-init", y_addr, initial_y, 1)

    ordered = (
        ("rnd-order-w-x-a", x_addr, data_a, flag_a),
        ("rnd-order-w-x-b", x_addr, data_b, flag_b),
        ("rnd-order-w-y-c", y_addr, data_c, flag_c),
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

    x_read = await _read_and_settle(agent, "rnd-order-r-x", x_addr, 1, 0)
    assert x_read.expected == _expected(data_b, flag_b, 1, 0)
    assert x_read.observed == _expected(data_b, flag_b, 1, 0)
    # Negative check: the earlier same-address payload must not survive.
    assert x_read.observed != _expected(data_a, flag_a, 1, 0)

    y_read = await _read_and_settle(agent, "rnd-order-r-y", y_addr, 1, 0)
    assert y_read.expected == _expected(data_c, flag_c, 1, 0)
    assert y_read.observed == _expected(data_c, flag_c, 1, 0)

    await _finish_and_check(agent, writes=5, reads=2)



# ---------------------------------------------------------------------------
# SC-OFFSET-FORMULA-MATRIX
# The six ftqOffset/isRVC combinations on six random/boundary stored values,
# comparing the modulo-2**56 delta and the flag separately.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-OFFSET-FORMULA-MATRIX")
async def test_random_offset_matrix(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "offset")
    agent = gpamem_agent

    stored = [
        (0, rng.randrange(2)),
        (1, rng.randrange(2)),
        (2, rng.randrange(2)),
        (MASK56, rng.randrange(2)),
        (MASK56 - 1, rng.randrange(2)),
        (rng.getrandbits(56), rng.randrange(2)),
    ]
    for addr, (value, flag) in enumerate(stored):
        await _write_and_commit(agent, "rnd-off-w%d" % addr, addr, value, flag)

    combos = [(0, 0), (0, 1), (1, 0), (1, 1), (31, 0), (31, 1)]
    rng.shuffle(combos)

    reads = 0
    for addr, (value, flag) in enumerate(stored):
        for offset, is_rvc in combos:
            record = await _read_and_settle(
                agent,
                "rnd-off-r%d-%d-%d" % (addr, offset, is_rvc),
                addr,
                offset,
                is_rvc,
            )
            expected = _expected(value, flag, offset, is_rvc)
            assert record.expected == expected
            assert record.observed == expected
            delta = 0 if flag else _signed_offset(offset, is_rvc)
            assert (record.observed.gpaddr - value) & MASK56 == delta & MASK56
            assert record.observed.flag == flag
            reads += 1

    await _finish_and_check(agent, writes=len(stored), reads=reads)


# ---------------------------------------------------------------------------
# SC-BANK-ENTRY-BOUNDARY
# Random payloads on address 0/63, bank-internal entry 0/15 representatives and
# random extra entries; the high-2/low-4 decode and read-back must still hold.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-BANK-ENTRY-BOUNDARY")
async def test_random_bank_entry_decode(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "bank")
    agent = gpamem_agent

    boundary = [0, 15, 16, 32, 47, 63]
    used = set(boundary)
    extras = []
    while len(extras) < 2:
        addr = rng.randrange(64)
        if addr in used:
            continue
        used.add(addr)
        extras.append(addr)
    plan = boundary + extras

    shadow = {}
    for addr in plan:
        shadow[addr] = (rng.getrandbits(56), rng.randrange(2))
    for addr in plan:
        data, flag = shadow[addr]
        await _write_and_commit(agent, "rnd-bank-w%d" % addr, addr, data, flag)

    assert {addr >> 4 for addr in boundary} == {0, 1, 2, 3}
    assert 0 in shadow and 63 in shadow
    assert any((addr & 0xF) == 0 for addr in boundary)
    assert any((addr & 0xF) == 15 for addr in boundary)

    for addr in plan:
        assert (addr >> 4) == addr // 16
        assert (addr & 0xF) == addr % 16
        data, flag = shadow[addr]
        record = await _read_and_settle(agent, "rnd-bank-r%d" % addr, addr, 1, 0)
        expected = _expected(data, flag, 1, 0)
        assert record.expected == expected
        assert record.observed == expected

    await _finish_and_check(agent, writes=len(plan), reads=len(plan))



# ---------------------------------------------------------------------------
# SC-READ-ACCEPT-PTR-BOUNDARY
# Entry 0/63 and entry 1 with ftqOffset=31 chosen, with random 1..3 idle edges
# between acceptances; every response must match the pointer latched at T.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-READ-ACCEPT-PTR-BOUNDARY")
async def test_random_read_pointer_boundary(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "ptr")
    agent = gpamem_agent

    seeded = {
        0: (rng.getrandbits(56), rng.randrange(2)),
        63: (rng.getrandbits(56), rng.randrange(2)),
        1: (rng.getrandbits(56), rng.randrange(2)),
    }
    for addr, (data, flag) in seeded.items():
        await _write_and_commit(agent, "rnd-ptr-w%d" % addr, addr, data, flag)

    gaps = [rng.randrange(1, 4) for _ in range(2)]

    r0 = await agent.issue_read(uid="rnd-ptr-r0", ptr=0, offset=1, is_rvc=0)
    await agent.accept_read(r0)
    await agent.idle(gaps[0])

    r63 = await agent.issue_read(uid="rnd-ptr-r63", ptr=63, offset=1, is_rvc=0)
    await agent.accept_read(r63)
    await agent.idle(gaps[1])

    r1 = await agent.issue_read(uid="rnd-ptr-r1", ptr=1, offset=31, is_rvc=0)
    await agent.accept_read(r1)
    await agent.idle(1)

    assert r63.accepted_cycle == r0.accepted_cycle + gaps[0] + 1
    assert r1.accepted_cycle == r63.accepted_cycle + gaps[1] + 1

    for record, addr, offset, is_rvc in (
        (r0, 0, 1, 0),
        (r63, 63, 1, 0),
        (r1, 1, 31, 0),
    ):
        data, flag = seeded[addr]
        assert record.status == STATUS_COMPLETED
        assert record.completed_cycle == record.accepted_cycle + 1
        expected = _expected(data, flag, offset, is_rvc)
        assert record.expected == expected
        assert record.observed == expected

    # The latched pointer, not the held previous one, drives each response.
    assert r63.observed.gpaddr != r0.observed.gpaddr

    await _finish_and_check(agent, writes=3, reads=3)


# ---------------------------------------------------------------------------
# SC-READ-SINGLE-BACKTOBACK
# One single read plus four random-pointer reads accepted on consecutive edges,
# each response exactly one edge after its own acceptance.
# ---------------------------------------------------------------------------
@pytest.mark.scenario("SC-READ-SINGLE-BACKTOBACK")
async def test_random_read_back_to_back(gpa_mem__gpamem_agent, random_seed):
    gpamem_agent = gpa_mem__gpamem_agent
    rng = _rng(random_seed, "b2b")
    agent = gpamem_agent

    addrs = rng.sample(range(64), 4)
    seeded = {addr: (rng.getrandbits(56), rng.randrange(2)) for addr in addrs}
    for addr in addrs:
        data, flag = seeded[addr]
        await _write_and_commit(agent, "rnd-b2b-w%d" % addr, addr, data, flag)

    single = await _read_and_settle(agent, "rnd-b2b-single", addrs[0], 1, 0)
    first_data, first_flag = seeded[addrs[0]]
    assert single.expected == _expected(first_data, first_flag, 1, 0)
    assert single.observed == _expected(first_data, first_flag, 1, 0)

    records = []
    for index, ptr in enumerate(addrs):
        record = await agent.issue_read(
            uid="rnd-b2b-r%d" % index, ptr=ptr, offset=1, is_rvc=0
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
        expected = _expected(data, flag, 1, 0)
        assert record.expected == expected
        assert record.observed == expected

    await _finish_and_check(agent, writes=4, reads=5)
