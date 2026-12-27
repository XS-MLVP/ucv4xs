"""Concrete finite histories for the active LCredit2Decoupled scenarios.

The candidate leaf rules remain inferred because the startup inputs contain no
independent protocol, producer, consumer, or parent contract.  Every expected
image below comes from the input-history ledger, not from a live DUT observation.
The native monitor supplies the actual boundary image and typed internal
diagnostics for comparison.
"""

from dataclasses import dataclass

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.model import CAPACITY
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FIELD_WIDTHS, FLIT_WIDTH, OUTPUT_FIELDS, Flit


ISSUE = 2
INHIBIT = 0

A = Flit(
    0x602580000000000857292D402C019,
    (
        0x9,
        0x401,
        0x805,
        0x25A,
        0x5CA,
        0x01,
        0x100000000001,
        1,
        0,
        1,
        0,
        1,
        0x101,
        0,
    ),
)


def _bit_control(field, source_bit, output_bit):
    fields = list(A.fields)
    fields[OUTPUT_FIELDS.index(field)] ^= 1 << output_bit
    return Flit(A.word ^ (1 << source_bit), tuple(fields))


B = _bit_control("txnID", 15, 0)
C = _bit_control("txnID", 16, 1)
D = _bit_control("txnID", 17, 2)
E = _bit_control("txnID", 18, 3)
F = _bit_control("txnID", 19, 4)
Z1 = Flit(
    0x602580000000000817292D402C019,
    A.fields[:5] + (0x00,) + A.fields[6:],
)
Z2 = Flit(
    0x602580000000000817292D4024019,
    B.fields[:5] + (0x00,) + B.fields[6:],
)
HIGH_OPCODE = Flit(
    0x602580000000000C17292D402C019,
    A.fields[:5] + (0x10,) + A.fields[6:],
)


INPUT_BIT_OFFSETS = {
    "qos": 0,
    "srcID": 4,
    "txnID": 15,
    "fwdNID": 27,
    "fwdTxnID": 38,
    "opcode": 50,
    "addr": 55,
    "ns": 100,
    "doNotGoToSD": 101,
    "retToSrc": 102,
    "traceTag": 103,
    "mpam_perfMonGroup": 114,
    "mpam_partID": 105,
    "mpam_mpamNS": 104,
}


def _fields_from_word(word):
    """Decode a raw input word using only the frozen field-width contract."""
    fields = []
    for name, width in FIELD_WIDTHS:
        offset = INPUT_BIT_OFFSETS[name]
        fields.append((word >> offset) & ((1 << width) - 1))
    return tuple(fields)


def _word_from_fields(fields):
    """Encode independently supplied fields using the frozen field-width contract."""
    word = 0
    for (name, width), value in zip(FIELD_WIDTHS, fields, strict=True):
        assert 0 <= value < (1 << width)
        word |= value << INPUT_BIT_OFFSETS[name]
    return word


# Complementary 115-bit patterns with nonzero opcodes, so both values can
# occupy every FIFO slot and both transitions are observable without zero-drop.
PATTERN_LOW = 0x15 << 50
PATTERN_HIGH = ((1 << FLIT_WIDTH) - 1) ^ PATTERN_LOW
PATTERN_LOW_FLIT = Flit(PATTERN_LOW, _fields_from_word(PATTERN_LOW))
PATTERN_HIGH_FLIT = Flit(PATTERN_HIGH, _fields_from_word(PATTERN_HIGH))


@dataclass(frozen=True)
class Edge:
    """One planned edge with input-history credit and FIFO consequences."""

    balance: int
    grant: bool = False
    state: int = INHIBIT
    ready: bool = False
    offer: Flit | None = None
    remove: Flit | None = None
    probe: bool = False
    stale_opcode: int | None = None


def _initial_grants(count):
    return tuple(
        Edge(balance, grant=True, state=ISSUE)
        for balance in range(1, count + 1)
    )


class History:
    """Project a finite schedule independently and check every public image."""

    def __init__(self, l_credit2_decoupled_env):
        assert not l_credit2_decoupled_env.missing_observations, l_credit2_decoupled_env.missing_observations
        self.env = l_credit2_decoupled_env
        self.balance = 0
        self.grant = False
        self.queue = []
        self.ledger = {}
        self.read_slot = self.write_slot = 0
        self.epoch = 1
        self.ordinal = 0
        self._image(
            l_credit2_decoupled_env.latest,
            0,
            False,
            self.queue,
            self.read_slot,
            self.write_slot,
        )
        assert not l_credit2_decoupled_env.latest.reset
        self._obligations()

    @staticmethod
    def _image(sample, balance, grant, queue, read_slot, write_slot):
        internal = sample.queue
        assert (internal.inflight, internal.pool, internal.count) == (
            balance,
            CAPACITY - balance,
            len(queue),
        )
        assert internal.inflight + internal.pool == CAPACITY
        assert 0 <= internal.count <= internal.pool <= CAPACITY
        assert (internal.read_address, internal.write_address) == (
            read_slot,
            write_slot,
        )
        assert sample.grant is grant
        assert sample.reclaim is (balance == 0)
        assert internal.head_valid == bool(queue)

        head = queue[0][0] if queue else None
        present = head is not None and head.opcode != 0
        assert sample.valid is present
        expected = (
            dict(zip(OUTPUT_FIELDS, head.fields, strict=True))
            if present
            else None
        )
        observed = (
            dict(zip(OUTPUT_FIELDS, sample.fields, strict=True))
            if sample.fields is not None
            else None
        )
        assert observed == expected
        if head is not None:
            assert sample.raw_opcode == head.opcode

    def _obligations(self):
        actual = tuple(
            ((uid.epoch, uid.ordinal), status)
            for uid, status in self.env.ledger
        )
        assert actual == tuple(self.ledger.items())
        assert tuple(
            (uid.epoch, uid.ordinal) for uid in self.env.pending
        ) == tuple(uid for _, uid in self.queue)

    async def run(self, *edges, held_reset=False):
        for edge in edges:
            await self._edge(edge, held_reset=held_reset)

    async def _edge(self, edge, *, held_reset):
        l_credit2_decoupled_env = self.env
        previous_cycle = l_credit2_decoupled_env.cycle_count
        write = edge.offer is not None and not edge.probe
        read = edge.remove is not None
        assert edge.balance == self.balance + int(edge.grant) - int(write)

        expected_queue = self.queue.copy()
        expected_ledger = self.ledger.copy()
        completed = zero_removed = offered = accepted = rejected = None
        if read:
            flit, uid = expected_queue.pop(0)
            assert flit == edge.remove
            if flit.opcode == 0:
                zero_removed = uid
                expected_ledger[uid] = "zero-removed"
            else:
                assert edge.ready
                completed = uid
                expected_ledger[uid] = "completed"

        if edge.offer is not None:
            assert not held_reset and edge.probe == (self.balance == 0)
            self.ordinal += 1
            offered = (self.epoch, self.ordinal)
            if write:
                accepted = offered
                expected_queue.append((edge.offer, offered))
                expected_ledger[offered] = "accepted"
            else:
                rejected = offered
                expected_ledger[offered] = "rejected"

        next_read = (self.read_slot + int(read)) % CAPACITY
        next_write = (self.write_slot + int(write)) % CAPACITY
        result = await l_credit2_decoupled_env.cycle(
            edge.offer,
            link_state=edge.state,
            ready=edge.ready,
            no_credit_probe=edge.probe,
        )
        assert result.cycle == previous_cycle + 1
        assert result.before.clock in (0, 1) and result.after.clock == 1
        assert 0 < result.after.tick - result.before.tick <= 2
        self._image(
            result.before,
            self.balance,
            self.grant,
            self.queue,
            self.read_slot,
            self.write_slot,
        )
        self._image(
            result.after,
            edge.balance,
            edge.grant,
            expected_queue,
            next_read,
            next_write,
        )
        word = edge.offer.word if edge.offer is not None else 0
        for sample in (result.before, result.after):
            assert (sample.reset, sample.link_state, sample.ready) == (
                held_reset,
                edge.state,
                edge.ready,
            )
            assert (sample.flit_valid, sample.flit_word) == (
                edge.offer is not None,
                word,
            )

        expected_eligible = write if edge.offer is not None else None
        assert result.ingress_eligible is expected_eligible
        internal = result.before.queue
        assert (
            internal.accept,
            internal.request,
            internal.write,
            internal.read,
        ) == (write, write, write, read)
        if write:
            assert internal.write_data is not None
        if edge.stale_opcode is not None:
            assert not self.queue and not internal.head_valid
            assert (
                result.before.raw_opcode
                == result.after.raw_opcode
                == edge.stale_opcode
            )
        assert (result.before.valid and result.before.ready) == (
            completed is not None
        )
        observed_uids = (
            result.offered,
            result.accepted,
            result.completed,
            result.zero_removed,
            result.rejected,
        )
        actual = tuple(
            None if uid is None else (uid.epoch, uid.ordinal)
            for uid in observed_uids
        )
        assert actual == (
            offered,
            accepted,
            completed,
            zero_removed,
            rejected,
        )

        self.balance, self.grant = edge.balance, edge.grant
        self.queue, self.ledger = expected_queue, expected_ledger
        self.read_slot, self.write_slot = next_read, next_write
        self._obligations()

    async def controls(self, *, state, ready=False):
        l_credit2_decoupled_env = self.env
        previous = l_credit2_decoupled_env.latest
        cycle = l_credit2_decoupled_env.cycle_count
        sample = await l_credit2_decoupled_env.set_controls(link_state=state, ready=ready)
        assert (sample.tick, sample.clock, l_credit2_decoupled_env.cycle_count) == (
            previous.tick,
            previous.clock,
            cycle,
        )
        assert (sample.link_state, sample.ready, sample.flit_valid) == (
            state,
            ready,
            False,
        )
        self._image(
            sample,
            self.balance,
            self.grant,
            self.queue,
            self.read_slot,
            self.write_slot,
        )
        return sample

    async def reset(self, *, state=INHIBIT):
        """Check asynchronous revocation, reset hold, and quiet release."""
        l_credit2_decoupled_env = self.env
        previous = await self.controls(state=state)
        cycle = l_credit2_decoupled_env.cycle_count
        cancelled = dict.fromkeys(
            (uid for _, uid in self.queue),
            "cancelled",
        )
        sample = await l_credit2_decoupled_env.set_reset(True)
        assert (sample.tick, sample.clock, l_credit2_decoupled_env.cycle_count) == (
            previous.tick,
            previous.clock,
            cycle,
        )
        assert sample.reset and not sample.flit_valid
        self._image(sample, 0, False, (), 0, 0)
        assert (
            sample.queue.accept,
            sample.queue.request,
            sample.queue.write,
            sample.queue.read,
        ) == (0, 0, 0, 0)
        self.balance = self.read_slot = self.write_slot = self.ordinal = 0
        self.grant = False
        self.queue.clear()
        self.epoch += 1
        self.ledger.update(cancelled)
        self._obligations()

        await self.run(
            Edge(0, state=state, ready=True),
            held_reset=True,
        )
        previous, cycle = l_credit2_decoupled_env.latest, l_credit2_decoupled_env.cycle_count
        sample = await l_credit2_decoupled_env.set_reset(False)
        assert (sample.tick, sample.clock, l_credit2_decoupled_env.cycle_count) == (
            previous.tick,
            previous.clock,
            cycle,
        )
        assert not sample.reset and not sample.flit_valid
        self._image(sample, 0, False, (), 0, 0)
        self._obligations()

    async def close_epoch(self, *, final=False):
        self._obligations()
        assert not self.queue
        reset_for_credit = self.balance > 0
        if reset_for_credit:
            await self.reset()
        await self.controls(state=INHIBIT, ready=True)
        if final:
            cycle = self.env.cycle_count
            await self.env.finish(timeout_cycles=0, observe_cycles=2)
            assert self.env.cycle_count == cycle + 2
            self._image(
                self.env.latest,
                0,
                False,
                (),
                self.read_slot,
                self.write_slot,
            )
            self._obligations()
        else:
            await self.run(Edge(0, ready=True), Edge(0, ready=True))
            if not reset_for_credit:
                await self.reset()


FULL_PREFIX = (
    *_initial_grants(4),
    Edge(4, state=ISSUE, ready=True),
    Edge(3, state=ISSUE, ready=True, offer=A),
    Edge(2, state=ISSUE, offer=B),
    Edge(1, state=ISSUE, offer=C),
    Edge(0, state=ISSUE, offer=D),
    Edge(0, state=ISSUE),
    Edge(0, state=ISSUE),
)
FULL_RELEASE = (
    Edge(0, state=ISSUE, ready=True, remove=A),
    Edge(1, grant=True, state=ISSUE),
    Edge(0, state=ISSUE, offer=E),
    *(Edge(0, ready=True, remove=flit) for flit in (B, C, D, E)),
)

WRAP_PREFIX = (
    *_initial_grants(4),
    Edge(3, state=ISSUE, offer=A),
    Edge(2, state=ISSUE, offer=B),
)
WRAP_CONCURRENT = (
    Edge(1, state=ISSUE, ready=True, offer=C, remove=A),
    Edge(1, grant=True, state=ISSUE, ready=True, offer=D, remove=B),
    Edge(1, grant=True, state=ISSUE, ready=True, offer=E, remove=C),
    Edge(1, grant=True, state=ISSUE, ready=True, offer=F, remove=D),
    Edge(1, ready=True, remove=E),
    Edge(1, ready=True, remove=F),
)


def _zero_prefix(first_zero):
    return (
        *_initial_grants(4),
        Edge(3, offer=A),
        Edge(2, offer=first_zero),
        Edge(1, offer=Z2),
        Edge(1),
        Edge(1, ready=True, remove=A),
    )


@pytest.mark.scenario("CASE-GRANT-STATE-PROBE")
async def test_grant_register_across_state_probe(l_credit2_decoupled_env):
    """Hold or clear a registered grant across each non-issue code."""
    history = History(l_credit2_decoupled_env)
    for state in (0, 1, 3, ISSUE):
        still_issuing = state == ISSUE
        balance = 2 if still_issuing else 1
        await history.run(*_initial_grants(1))
        await history.controls(state=state)
        await history.run(Edge(balance, grant=still_issuing, state=state))
        await history.controls(state=ISSUE)
        await history.run(Edge(balance + 1, grant=True, state=ISSUE))
        await history.close_epoch(final=still_issuing)


@pytest.mark.scenario("CASE-BOUNDARY")
async def test_fifo_empty_full_and_first_release(l_credit2_decoupled_env):
    """Contrast first release/regrant with continued full stalls."""
    history = History(l_credit2_decoupled_env)
    await history.run(*FULL_PREFIX, *FULL_RELEASE)
    await history.close_epoch()
    await history.run(
        *FULL_PREFIX,
        Edge(0, state=ISSUE),
        Edge(0, state=ISSUE),
        *FULL_RELEASE,
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-FIFO-WRAP")
async def test_fifo_concurrent_read_write_and_two_pointer_wraps(l_credit2_decoupled_env):
    """Check simultaneous read/write through both physical pointer wraps."""
    history = History(l_credit2_decoupled_env)
    await history.run(*WRAP_PREFIX, *WRAP_CONCURRENT)
    await history.close_epoch()
    await history.run(
        *WRAP_PREFIX,
        Edge(2, state=ISSUE, ready=True, remove=A),
        Edge(2, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-CAPACITY")
async def test_capacity_ledger_on_finite_histories(l_credit2_decoupled_env):
    """Check finite empty, full-release, concurrent-wrap, and zero witnesses."""
    history = History(l_credit2_decoupled_env)
    for probe in (False, True):
        release = Edge(
            0,
            state=ISSUE,
            ready=True,
            remove=A,
            offer=F if probe else None,
            probe=probe,
        )
        await history.run(
            *FULL_PREFIX,
            release,
            *FULL_RELEASE[1:],
        )
        await history.close_epoch()
    await history.run(*WRAP_PREFIX, *WRAP_CONCURRENT)
    await history.close_epoch()
    await history.run(
        *_zero_prefix(Z1),
        Edge(0, offer=B, remove=Z1),
        Edge(0, ready=True, remove=Z2),
        Edge(0, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-ZERO")
async def test_zero_heads_remove_once_with_ready_and_write_controls(l_credit2_decoupled_env):
    """Check adjacent zero removal and the matched nonzero opcode control."""
    history = History(l_credit2_decoupled_env)
    for ready in (False, True):
        await history.run(
            *_zero_prefix(Z1),
            Edge(0, ready=ready, offer=B, remove=Z1),
            Edge(0, ready=not ready, remove=Z2),
            Edge(0, ready=True, remove=B),
        )
        await history.close_epoch()
    await history.run(
        *_zero_prefix(HIGH_OPCODE),
        Edge(0, offer=B),
        Edge(0, ready=True, remove=HIGH_OPCODE),
        Edge(0, ready=True, remove=Z2),
        Edge(0, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-ZERO-EMPTY")
async def test_empty_stale_zero_read_never_consumes(l_credit2_decoupled_env):
    """Contrast a once-valid zero slot with invalid empty stale reads."""
    history = History(l_credit2_decoupled_env)
    await history.run(
        *_initial_grants(4),
        Edge(3, ready=True, offer=Z1),
        Edge(2, ready=True, offer=A, remove=Z1),
        Edge(1, ready=True, offer=C, remove=A),
        Edge(0, ready=True, offer=D, remove=C),
        Edge(0, ready=True, remove=D),
        Edge(0, stale_opcode=0),
        Edge(0, ready=True, stale_opcode=0),
        Edge(1, grant=True, state=ISSUE, ready=True, stale_opcode=0),
        Edge(0, ready=True, offer=B),
        Edge(0, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-NORMAL", "CASE-FIFO-WRAP")
async def test_complementary_flits_toggle_every_slot_and_delivery_bit(l_credit2_decoupled_env):
    """Exercise both bit transitions through every RAM slot and public field."""
    history = History(l_credit2_decoupled_env)
    await history.run(
        *_initial_grants(4),
        Edge(3, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(2, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(1, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(0, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(0, state=ISSUE, ready=True, remove=PATTERN_LOW_FLIT),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            remove=PATTERN_LOW_FLIT,
        ),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            offer=PATTERN_HIGH_FLIT,
            remove=PATTERN_LOW_FLIT,
        ),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            offer=PATTERN_HIGH_FLIT,
            remove=PATTERN_LOW_FLIT,
        ),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            offer=PATTERN_HIGH_FLIT,
            remove=PATTERN_HIGH_FLIT,
        ),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            offer=PATTERN_HIGH_FLIT,
            remove=PATTERN_HIGH_FLIT,
        ),
        Edge(
            2,
            grant=True,
            state=ISSUE,
            ready=True,
            remove=PATTERN_HIGH_FLIT,
        ),
        Edge(
            3,
            grant=True,
            state=ISSUE,
            ready=True,
            remove=PATTERN_HIGH_FLIT,
        ),
        Edge(4, grant=True, state=ISSUE),
        Edge(3, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(2, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(1, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(0, state=ISSUE, offer=PATTERN_LOW_FLIT),
        Edge(0, state=ISSUE, ready=True, remove=PATTERN_LOW_FLIT),
        Edge(0, state=INHIBIT, ready=True, remove=PATTERN_LOW_FLIT),
        Edge(0, state=INHIBIT, ready=True, remove=PATTERN_LOW_FLIT),
        Edge(0, state=INHIBIT, ready=True, remove=PATTERN_LOW_FLIT),
    )
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-DELIVERY-FIELDS", "CASE-NORMAL")
async def test_single_field_boundaries_change_between_handshakes(l_credit2_decoupled_env):
    """Deliver adjacent flits that differ in one field and every boundary bit."""
    assert _word_from_fields(A.fields) == A.word
    fields = A.fields
    sequence = [A]
    changes = (
        ("qos", 1),
        ("srcID", 1),
        ("txnID", 1),
        ("fwdNID", 1),
        ("fwdTxnID", 1),
        ("opcode", 0x10),
        ("addr", 1 << 44),
        ("addr", 1),
        ("ns", 1),
        ("doNotGoToSD", 1),
        ("retToSrc", 1),
        ("traceTag", 1),
        ("mpam_perfMonGroup", 1),
        ("mpam_partID", 1 << 8),
        ("mpam_partID", 1),
        ("mpam_mpamNS", 1),
    )
    for field, mask in changes:
        updated = list(fields)
        updated[OUTPUT_FIELDS.index(field)] ^= mask
        fields = tuple(updated)
        sequence.append(Flit(_word_from_fields(fields), fields))
    assert len(sequence) == 17

    history = History(l_credit2_decoupled_env)
    edges = [
        *_initial_grants(4),
        Edge(3, state=ISSUE, offer=sequence[0]),
        Edge(2, state=ISSUE, offer=sequence[1]),
        Edge(1, state=ISSUE, offer=sequence[2]),
        Edge(0, state=ISSUE, offer=sequence[3]),
        Edge(0, state=ISSUE, ready=True, remove=sequence[0]),
        Edge(
            1,
            grant=True,
            state=ISSUE,
            ready=True,
            remove=sequence[1],
        ),
    ]
    for index in range(4, len(sequence)):
        edges.append(
            Edge(
                1,
                grant=True,
                state=ISSUE,
                ready=True,
                offer=sequence[index],
                remove=sequence[index - 2],
            )
        )
    edges.extend(
        (
            Edge(1, state=INHIBIT, ready=True, remove=sequence[15]),
            Edge(1, state=INHIBIT, ready=True, remove=sequence[16]),
        )
    )
    await history.run(*edges)
    await history.close_epoch(final=True)


@pytest.mark.scenario("CASE-RECOVERY")
async def test_async_reset_revokes_four_prestates(l_credit2_decoupled_env):
    """Cancel all four local prestates and recover with a fresh UID."""
    history = History(l_credit2_decoupled_env)
    for balance, queued in ((0, False), (1, False), (0, True), (1, True)):
        await history.run(
            *_initial_grants(balance + int(queued)),
        )
        if queued:
            await history.run(Edge(balance, offer=A))
        await history.reset(state=ISSUE)
        await history.run(
            Edge(1, grant=True, state=ISSUE, ready=True),
            Edge(0, ready=True, offer=E),
            Edge(0, ready=True, remove=E),
        )
        await history.close_epoch(final=balance == 1 and queued)
