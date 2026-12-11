"""Native leaf histories for the CK checkpoints in the verification spec."""

from dataclasses import dataclass

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import OUTPUT_FIELDS, Flit


ISSUE = 2
INHIBIT = 0
CAPACITY = 4

# Verification spec, “字段位型及大空间抽样”. The baseline and the single-bit
# controls specify source bit and expected output bit separately.
A = Flit(
    0x602580000000000857292D402C019,
    (0x9, 0x401, 0x805, 0x25A, 0x5CA, 0x01, 0x100000000001,
     1, 0, 1, 0, 1, 0x101, 0),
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
Z1 = Flit(0x602580000000000817292D402C019, A.fields[:5] + (0x00,) + A.fields[6:])
Z2 = Flit(0x602580000000000817292D4024019, B.fields[:5] + (0x00,) + B.fields[6:])
HIGH_OPCODE = Flit(0x602580000000000C17292D402C019, A.fields[:5] + (0x10,) + A.fields[6:])
FIELD_CONTROLS = (
    ("qos", 0, 0), ("srcID", 4, 0), ("txnID", 15, 0),
    ("fwdNID", 27, 0), ("fwdTxnID", 38, 0), ("opcode", 54, 4),
    ("addr", 99, 44), ("addr", 55, 0), ("ns", 100, 0),
    ("doNotGoToSD", 101, 0), ("retToSrc", 102, 0), ("traceTag", 103, 0),
    ("mpam_perfMonGroup", 114, 0), ("mpam_partID", 113, 8),
    ("mpam_partID", 105, 0), ("mpam_mpamNS", 104, 0),
    # Leaf-port controls from the accepted input's Appendix A. Each tuple
    # names the raw input bit and the separately expected output field bit.
    ("qos", 1, 1), ("qos", 2, 2),
    ("srcID", 6, 2), ("srcID", 7, 3), ("srcID", 8, 4),
    ("srcID", 9, 5), ("srcID", 11, 7), ("srcID", 12, 8),
    ("srcID", 13, 9),
    ("fwdNID", 29, 2), ("fwdNID", 32, 5), ("fwdNID", 34, 7),
    ("fwdNID", 35, 8), ("fwdNID", 37, 10),
    ("fwdTxnID", 42, 4), ("fwdTxnID", 43, 5), ("fwdTxnID", 47, 9),
    ("fwdTxnID", 49, 11),
    ("opcode", 51, 1), ("opcode", 52, 2), ("opcode", 53, 3),
    ("addr", 56, 1), ("addr", 57, 2), ("addr", 61, 6),
    ("addr", 63, 8), ("addr", 64, 9), ("addr", 65, 10),
    ("addr", 72, 17), ("addr", 74, 19), ("addr", 75, 20),
    ("addr", 77, 22), ("addr", 78, 23), ("addr", 79, 24),
    ("addr", 80, 25), ("addr", 81, 26), ("addr", 82, 27),
    ("addr", 85, 30), ("addr", 86, 31), ("addr", 87, 32),
    ("addr", 89, 34), ("addr", 90, 35), ("addr", 91, 36),
    ("addr", 93, 38), ("addr", 94, 39), ("addr", 95, 40),
    ("addr", 96, 41), ("addr", 97, 42), ("addr", 98, 43),
    ("mpam_partID", 106, 1), ("mpam_partID", 107, 2), ("mpam_partID", 108, 3),
    ("mpam_partID", 109, 4), ("mpam_partID", 110, 5),
)

# These outcomes compare fixed leaf candidates from the input history.
# The accepted sources still lack an independent system-level contract.
leaf_candidate = pytest.mark.uncertain(
    reason=(
        "The leaf rule and physical bit-layout evidence is inferred for this history "
        "(OPEN-SPEC-01, OPEN-VERIFY-01)."
    ),
    reference="docs/spec/verification/l_credit2_decoupled.md#stage-29-场景与测试入口核对",
)


@dataclass(frozen=True)
class Edge:
    """A planned edge with literal credit/grant and ordered removal expectations."""

    balance: int
    grant: bool = False
    state: int = INHIBIT
    ready: bool = False
    offer: Flit | None = None
    remove: Flit | None = None
    probe: bool = False
    stale_opcode: int | None = None


def _initial_grants(count):
    return tuple(Edge(balance, grant=True, state=ISSUE) for balance in range(1, count + 1))


class History:
    """Check a finite input schedule against the public API's native snapshots.

    Project expected occupancy, head, slots and UID terminals from the
    schedule, including its explicit removal events. Each edge's expected
    images are constructed before advancing; observed values never change
    the scheduled state. The environment independently runs its scoreboard
    on the same snapshots, including the named RAM word comparison.
    """

    def __init__(self, env):
        assert not env.missing_observations, env.missing_observations
        self.env = env
        self.balance = 0
        self.grant = False
        self.queue = []
        self.ledger = {}
        self.read_slot = self.write_slot = 0
        self.epoch = 1
        self.ordinal = 0
        self._image(env.latest, 0, False, self.queue, 0, 0)
        assert not env.latest.reset
        self._obligations()

    @staticmethod
    def _image(sample, balance, grant, queue, read_slot, write_slot):
        internal = sample.queue
        assert (internal.inflight, internal.pool, internal.count) == (
            balance, CAPACITY - balance, len(queue)
        )
        assert internal.inflight + internal.pool == CAPACITY
        assert 0 <= internal.count <= internal.pool <= CAPACITY
        assert (internal.read_address, internal.write_address) == (read_slot, write_slot)
        assert sample.grant is grant
        assert sample.reclaim is (balance == 0)
        assert internal.head_valid == bool(queue)

        head = queue[0][0] if queue else None
        present = head is not None and head.opcode != 0
        assert sample.valid is present
        expected = dict(zip(OUTPUT_FIELDS, head.fields, strict=True)) if present else None
        observed = (
            dict(zip(OUTPUT_FIELDS, sample.fields, strict=True))
            if sample.fields is not None else None
        )
        assert observed == expected
        if head is not None:
            assert sample.raw_opcode == head.opcode

    def _obligations(self):
        actual = tuple(((uid.epoch, uid.ordinal), status) for uid, status in self.env.ledger)
        assert actual == tuple(self.ledger.items())
        assert tuple((uid.epoch, uid.ordinal) for uid in self.env.pending) == tuple(
            uid for _, uid in self.queue
        )

    async def run(self, *edges, held_reset=False):
        for edge in edges:
            await self._edge(edge, held_reset=held_reset)

    async def _edge(self, edge, *, held_reset):
        env = self.env
        previous_cycle = env.cycle_count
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
        result = await env.cycle(
            edge.offer, link_state=edge.state, ready=edge.ready, no_credit_probe=edge.probe
        )
        assert result.cycle == previous_cycle + 1
        assert result.before.clock in (0, 1) and result.after.clock == 1
        assert 0 < result.after.tick - result.before.tick <= 2
        self._image(result.before, self.balance, self.grant, self.queue, self.read_slot, self.write_slot)
        self._image(result.after, edge.balance, edge.grant, expected_queue, next_read, next_write)
        word = edge.offer.word if edge.offer is not None else 0
        for sample in (result.before, result.after):
            assert (sample.reset, sample.link_state, sample.ready) == (held_reset, edge.state, edge.ready)
            assert (sample.flit_valid, sample.flit_word) == (edge.offer is not None, word)

        expected_eligible = write if edge.offer is not None else None
        assert result.ingress_eligible is expected_eligible
        internal = result.before.queue
        assert (internal.accept, internal.request, internal.write, internal.read) == (
            write, write, write, read
        )
        if write:
            assert internal.write_data is not None
        if edge.stale_opcode is not None:
            assert not self.queue and not internal.head_valid
            assert result.before.raw_opcode == result.after.raw_opcode == edge.stale_opcode
        assert (result.before.valid and result.before.ready) == (completed is not None)
        observed_uids = (result.offered, result.accepted, result.completed, result.zero_removed, result.rejected)
        actual = tuple(None if uid is None else (uid.epoch, uid.ordinal) for uid in observed_uids)
        assert actual == (offered, accepted, completed, zero_removed, rejected)

        self.balance, self.grant = edge.balance, edge.grant
        self.queue, self.ledger = expected_queue, expected_ledger
        self.read_slot, self.write_slot = next_read, next_write
        self._obligations()

    async def controls(self, *, state, ready=False):
        env = self.env
        previous = env.latest
        cycle = env.cycle_count
        sample = await env.set_controls(link_state=state, ready=ready)
        assert (sample.tick, sample.clock, env.cycle_count) == (previous.tick, previous.clock, cycle)
        assert (sample.link_state, sample.ready, sample.flit_valid) == (state, ready, False)
        self._image(sample, self.balance, self.grant, self.queue, self.read_slot, self.write_slot)
        return sample

    async def reset(self, *, state=INHIBIT):
        """Revoke on the settled assertion, check hold and release independently."""
        env = self.env
        previous = await self.controls(state=state)
        cycle = env.cycle_count
        cancelled = dict.fromkeys((uid for _, uid in self.queue), "cancelled")
        sample = await env.set_reset(True)
        assert (sample.tick, sample.clock, env.cycle_count) == (previous.tick, previous.clock, cycle)
        assert sample.reset and not sample.flit_valid
        self._image(sample, 0, False, (), 0, 0)
        assert (sample.queue.accept, sample.queue.request, sample.queue.write, sample.queue.read) == (0, 0, 0, 0)
        self.balance = self.read_slot = self.write_slot = self.ordinal = 0
        self.grant = False
        self.queue.clear()
        self.epoch += 1
        self.ledger.update(cancelled)
        self._obligations()

        await self.run(Edge(0, state=state, ready=True), held_reset=True)
        previous, cycle = env.latest, env.cycle_count
        sample = await env.set_reset(False)
        assert (sample.tick, sample.clock, env.cycle_count) == (previous.tick, previous.clock, cycle)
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
            self._image(self.env.latest, 0, False, (), self.read_slot, self.write_slot)
            self._obligations()
        else:
            await self.run(Edge(0, ready=True), Edge(0, ready=True))
            if not reset_for_credit:
                await self.reset()


@leaf_candidate
@pytest.mark.scenario("CASE-GRANT")
async def test_grant_streak_saturation_and_concurrent_spend(l_credit2_decoupled_env):
    """Compare a four-cycle grant streak and the net credit of paired events."""
    history = History(l_credit2_decoupled_env)
    await history.run(*_initial_grants(4), Edge(4, state=ISSUE))
    await history.close_epoch()

    for spend in (True, False):
        # Both histories see the second grant. Only the first spends concurrently.
        balance = 1 if spend else 2
        first_spend = Edge(balance, grant=True, state=ISSUE, offer=A if spend else None)
        terminal = (Edge(0, ready=True, remove=A),) if spend else ()
        await history.run(
            *_initial_grants(1),
            first_spend,
            Edge(balance - 1, offer=B),
            *terminal,
            Edge(balance - 1, ready=True, remove=B),
        )
        await history.close_epoch(final=not spend)


@leaf_candidate
@pytest.mark.scenario("CASE-GRANT-STATE-PROBE")
async def test_registered_grant_across_leaf_state_changes(l_credit2_decoupled_env):
    """Test grant retention without an edge and register updates for all codes."""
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


@leaf_candidate
@pytest.mark.scenario("CASE-ACCEPT")
async def test_adjacent_credited_flits_capture_under_backpressure(l_credit2_decoupled_env):
    """Submit A/B on two adjacent valid edges with and without fresh grants."""
    history = History(l_credit2_decoupled_env)
    for issue in (True, False):
        state = ISSUE if issue else INHIBIT
        first, second = (2, 2) if issue else (1, 0)
        await history.run(*_initial_grants(2))
        await history.controls(state=state)
        await history.run(
            Edge(first, grant=issue, state=state, offer=A),
            Edge(second, grant=issue, state=state, offer=B),
            Edge(second, ready=True, remove=A),
            Edge(second, ready=True, remove=B),
        )
        await history.close_epoch(final=not issue)


@leaf_candidate
@pytest.mark.scenario("CASE-ACCEPT-NO-CREDIT")
async def test_zero_balance_probe_cannot_borrow_first_grant(l_credit2_decoupled_env):
    """Isolate an uncredited pulse and compare a later credited capture."""
    history = History(l_credit2_decoupled_env)
    for issue_on_probe in (False, True):
        await history.run(
            Edge(int(issue_on_probe), grant=issue_on_probe,
                 state=ISSUE if issue_on_probe else INHIBIT, ready=True, offer=F, probe=True),
            Edge(1, grant=not issue_on_probe,
                 state=INHIBIT if issue_on_probe else ISSUE, ready=True),
            Edge(0, ready=True, offer=A),
            Edge(0, ready=True, remove=A),
        )
        await history.close_epoch(final=issue_on_probe)


FULL_PREFIX = (
    *_initial_grants(4),
    Edge(4, state=ISSUE, ready=True),  # Empty, all capacity already reserved.
    Edge(3, state=ISSUE, ready=True, offer=A),  # First write cannot bypass.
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


@leaf_candidate
@pytest.mark.scenario("CASE-BOUNDARY")
async def test_fifo_empty_full_and_first_release(l_credit2_decoupled_env):
    """Contrast the first release and regrant with two further full stalls."""
    history = History(l_credit2_decoupled_env)
    await history.run(*FULL_PREFIX, *FULL_RELEASE)
    await history.close_epoch()
    await history.run(
        *FULL_PREFIX, Edge(0, state=ISSUE), Edge(0, state=ISSUE), *FULL_RELEASE
    )
    await history.close_epoch(final=True)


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


@leaf_candidate
@pytest.mark.scenario("CASE-FIFO-WRAP")
async def test_fifo_concurrent_read_write_and_two_pointer_wraps(l_credit2_decoupled_env):
    """Wrap each physical slot index on its own edge and compare a read-only edge."""
    history = History(l_credit2_decoupled_env)
    await history.run(*WRAP_PREFIX, *WRAP_CONCURRENT)
    await history.close_epoch()
    await history.run(
        *WRAP_PREFIX,
        Edge(2, state=ISSUE, ready=True, remove=A),
        Edge(2, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


def _zero_prefix(first_zero):
    return (
        *_initial_grants(4),
        Edge(3, offer=A),
        Edge(2, offer=first_zero),
        Edge(1, offer=Z2),
        Edge(1),
        Edge(1, ready=True, remove=A),
    )


@leaf_candidate
@pytest.mark.scenario("CASE-CAPACITY")
async def test_capacity_ledger_on_finite_leaf_histories(l_credit2_decoupled_env):
    """Compare actual I/P/Q and finite resource use on three distinct histories."""
    history = History(l_credit2_decoupled_env)
    for probe in (False, True):
        release = Edge(0, state=ISSUE, ready=True, remove=A, offer=F if probe else None, probe=probe)
        await history.run(*FULL_PREFIX, release, *FULL_RELEASE[1:])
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


@leaf_candidate
@pytest.mark.scenario("CASE-NORMAL")
async def test_delivery_retains_head_under_backpressure(l_credit2_decoupled_env):
    """Distinguish unstalled transfer, one stall, and three stalls with a later write."""
    history = History(l_credit2_decoupled_env)
    for stalls in (0, 1, 3):
        multi = stalls == 3
        balance = int(multi)
        waiting = ()
        if multi:
            waiting = (Edge(1), Edge(0, offer=B), Edge(0))
        elif stalls:
            waiting = (Edge(0),)
        await history.run(
            *_initial_grants(1 + balance),
            Edge(balance, ready=True, offer=A),
            *waiting,
            Edge(0, ready=True, remove=A),
        )
        if multi:
            await history.run(Edge(0, ready=True, remove=B))
        await history.close_epoch(final=multi)


@leaf_candidate
@pytest.mark.scenario("CASE-DELIVERY-FIELDS")
async def test_delivery_field_bit_controls_and_identity(l_credit2_decoupled_env):
    """Exercise each frozen bit mapping in both arrival orders and with a stall."""
    history = History(l_credit2_decoupled_env)
    pairs = tuple(
        (first, second, stall)
        for control in FIELD_CONTROLS
        for variant in (_bit_control(*control),)
        for first, second, stall in ((A, variant, False), (variant, A, True))
    )
    for index, (first, second, stall) in enumerate(pairs, start=1):
        second_write = Edge(0, offer=second) if stall else Edge(
            0, ready=True, offer=second, remove=first
        )
        await history.run(*_initial_grants(2), Edge(1, offer=first), second_write)
        if stall:
            await history.run(Edge(0, ready=True, remove=first))
        await history.run(Edge(0, ready=True, remove=second))
        await history.close_epoch(final=index == len(pairs))


@leaf_candidate
@pytest.mark.scenario("CASE-ZERO")
async def test_zero_heads_remove_once_with_ready_and_write_controls(l_credit2_decoupled_env):
    """Compare adjacent zero removals and the matched opcode-bit-4 control."""
    history = History(l_credit2_decoupled_env)
    for ready in (False, True):
        await history.run(
            *_zero_prefix(Z1),
            Edge(0, ready=ready, offer=B, remove=Z1),
            Edge(0, ready=not ready, remove=Z2),
            Edge(0, ready=True, remove=B),
        )
        await history.close_epoch()
    # Match the low-ready concurrent write except for the first zero's opcode.
    await history.run(
        *_zero_prefix(HIGH_OPCODE),
        Edge(0, offer=B),
        Edge(0, ready=True, remove=HIGH_OPCODE),
        Edge(0, ready=True, remove=Z2),
        Edge(0, ready=True, remove=B),
    )
    await history.close_epoch(final=True)


@leaf_candidate
@pytest.mark.scenario("CASE-ZERO-EMPTY")
async def test_empty_stale_zero_read_never_consumes(l_credit2_decoupled_env):
    """Return to the slot of a real zero and contrast stale data with validity."""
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


@leaf_candidate
@pytest.mark.scenario("CASE-RECLAIM")
async def test_reclaim_tracks_credit_during_dwell_refill_and_removal(l_credit2_decoupled_env):
    """Distinguish reclaim after spend from reclaim after a simultaneous refill."""
    history = History(l_credit2_decoupled_env)
    for refill in (False, True):
        balance = int(refill)
        await history.run(*_initial_grants(1))
        await history.controls(state=INHIBIT)
        await history.run(
            Edge(1), Edge(1),
            Edge(balance, grant=refill, state=ISSUE if refill else INHIBIT, offer=A),
            Edge(balance, ready=True, remove=A),
        )
        await history.close_epoch(final=refill)


@leaf_candidate
@pytest.mark.scenario("CASE-RECOVERY")
async def test_reset_revokes_four_prestates_then_delivers_new_uid(l_credit2_decoupled_env):
    """Cancel or clear each leaf prestate, then use a fresh grant to deliver N."""
    history = History(l_credit2_decoupled_env)
    for balance, queued in ((0, False), (1, False), (0, True), (1, True)):
        await history.run(*_initial_grants(balance + int(queued)))
        if queued:
            await history.run(Edge(balance, offer=A))
        # Preserve the pre-assertion registered grant in the credit-only case.
        await history.reset(state=ISSUE)
        await history.run(
            Edge(1, grant=True, state=ISSUE, ready=True),
            Edge(0, ready=True, offer=E),
            Edge(0, ready=True, remove=E),
        )
        await history.close_epoch(final=balance == 1 and queued)
