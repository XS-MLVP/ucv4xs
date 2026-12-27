"""Native transaction scenarios for the active stash_prefetcher contracts.

The registered env fixture supplies one native leaf and its transaction agent.
The hint-source stand-in submits Hint through offer for aligned representatives
or Cycle for gate, reset, and raw-address diagnostics. The parent stand-in
controls TX permission through Cycle and responds with an earlier checked
Accepted receipt. ResponseProbe is reserved for explicit leaf diagnostics.
The reset source uses the agent's phase-controlled reset API.

The plans use CycleResult.sampled and the unified before/after snapshots. Only
an actual rising-edge handshake authorizes an accepted or completed receipt.
O1 is the independent input, permission, and UID ledger check. O2 is a frozen
implementation expectation from the verification specification. O3 tracks the
external contracts that still need a source.

For each trajectory, apply completion obligation D from the specification.
Predeclare the history and service schedule within 256 edges. Drive bounded
settlement within 128 edges with explicit responses, audit every planned UID
terminal, then complete a fresh sentinel within 128 edges. End with TX
permission open and 16 quiet edges probing full IDs 0 through 15. During
diagnostics check zero unplanned accepts and consumes and preserve other UIDs.
"""

import os
import random

import pytest

from suites.cache.l2.testbenches.stash_prefetcher.coverage import Reconciled
from suites.cache.l2.testbenches.stash_prefetcher.transactions import Cycle, Hint, ResponseProbe

from .test_api import FIXED_VECTOR


SENTINEL_UID = 1000


class Trace:
    """A predeclared transaction history and independent, public-event ledger."""

    def __init__(self, stash_prefetcher_env, *, base=0x30000, uid_offset=0):
        self.env = stash_prefetcher_env
        self.base = base
        self.uid_offset = uid_offset
        self.plans = {}
        self.sampled = {}
        self.sent = {}
        self.accept_order = []
        self.done = set()
        self.dropped = set()
        self.cancelled = set()
        self.first_cycle = None
        self.last = None

    async def fresh(self):
        """Start the paired history at reset with a distinct range of UIDs."""
        await self.env.reset()
        return Trace(self.env, base=self.base, uid_offset=self.uid_offset + 2048)

    def hint(self, uid, txn_id, *, addr=None, expected_addr=None):
        assert uid not in self.plans
        addr = self.base + 64 * uid if addr is None else addr
        hint = Hint(addr, self.uid_offset + uid, expected_id=txn_id, expected_addr=expected_addr)
        fields = {**FIXED_VECTOR, "addr": addr if expected_addr is None else expected_addr}
        if txn_id is None:
            del fields["txnID"]
        else:
            fields["txnID"] = txn_id
        self.plans[uid] = fields
        return hint

    def candidate(self, snapshot, uid):
        if uid is None:
            assert snapshot.tx is None
        else:
            fields = self.plans[uid]
            assert snapshot.tx is not None
            assert {key: snapshot.tx[key] for key in fields} == fields

    def observe(self, result, stimulus, accept, *, reset=False):
        before, after = result.before, result.after
        if self.first_cycle is None:
            self.first_cycle = before.cycle
        if self.last is not None:
            assert before.cycle == self.last.before.cycle + 1
        self.last = result
        assert (before.reset, after.reset, after.after_cycle) == (reset, reset, before.cycle)
        hint = stimulus.hint
        qualified = not reset and hint is not None and hint.valid and hint.enabled
        if qualified:
            uid = hint.uid - self.uid_offset
            assert result.sampled is not None and uid not in self.sampled
            assert (result.sampled.uid, result.sampled.addr, result.sampled.cycle) == (
                hint.uid, hint.addr, before.cycle,
            )
            self.sampled[uid] = before
        else:
            assert result.sampled is None
        if accept is None:
            assert result.accepted is None and not before.tx_fire
        else:
            self.candidate(before, accept)
            receipt = result.accepted
            assert receipt is not None and before.tx_fire
            assert (receipt.uid, receipt.cycle, receipt.txn_id) == (
                self.uid_offset + accept, before.cycle, before.tx["txnID"],
            )
            assert accept in self.sampled and self.sampled[accept].cycle < before.cycle
            assert accept not in self.sent and accept not in self.dropped | self.cancelled
            assert receipt.txn_id not in {
                old.txn_id for uid, old in self.sent.items() if uid not in self.done | self.cancelled
            }
            assert dict(receipt.fields) == before.tx
            self.sent[accept] = receipt
            self.accept_order.append(accept)
        response = stimulus.response
        if response is None or isinstance(response, ResponseProbe):
            assert result.completed is None and not before.rsp_fire
        else:
            uid = response.uid - self.uid_offset
            assert self.sent[uid] is response and uid not in self.done
            assert response.cycle < before.cycle
            assert (before.rsp_id, before.rsp_valid, before.rsp_ready, before.rsp_fire) == (
                response.txn_id, True, True, True,
            )
            assert result.completed is response and not after.rsp_ready
            self.done.add(uid)
        for driven_uid in stimulus.candidate_drops:
            uid = driven_uid - self.uid_offset
            assert uid in self.sampled and uid not in self.sent and uid not in self.dropped
            self.dropped.add(uid)
        return result

    async def edge(self, *, hint=None, accept=None, ready=True, response=None,
                   empty=False, drops=(), reset=False):
        stimulus = Cycle(
            hint=hint, tx_ready=ready, response=response,
            accept_uid=None if accept is None else self.uid_offset + accept,
            forbid_tx=empty, candidate_drops=tuple(self.uid_offset + uid for uid in drops),
        )
        return self.observe(await self.env.cycle(stimulus), stimulus, accept, reset=reset)

    async def offer(self, hint, *, ready=False):
        result = await self.env.offer(hint, tx_ready=ready)
        return self.observe(result, Cycle(hint=hint, tx_ready=ready), None)

    async def issue(self, uid, txn_id, *, addr=None):
        hint = self.hint(uid, txn_id, addr=addr)
        offered = await self.offer(hint, ready=True)
        self.candidate(offered.after, uid)
        sent = await self.edge(accept=uid)
        assert sent.before.cycle == offered.before.cycle + 1
        return sent

    async def respond(self, uid, *, ready=False):
        receipt = self.sent[uid]
        result = await self.env.respond(receipt, tx_ready=ready)
        return self.observe(result, Cycle(tx_ready=ready, response=receipt), None)

    async def probe(self, txn_id, *, valid=False, owned=False, ready=False, empty=False):
        result = await self.edge(ready=ready, response=ResponseProbe(txn_id, valid), empty=empty)
        assert (result.before.rsp_id, result.before.rsp_valid) == (txn_id, valid)
        assert result.before.rsp_ready == result.after.rsp_ready == owned
        return result

    async def fill_issued(self, count=16):
        for txn_id in range(count):
            await self.issue(txn_id, txn_id)

    async def queue(self, uid, *, txn_id=0, drops=()):
        return await self.edge(hint=self.hint(uid, txn_id), empty=True, drops=drops)

    async def release_queue(self, prior, order, *, primed=False):
        """Use a single full-ID slot and reconcile each old head in sequence."""
        for index, uid in enumerate(order):
            if index or not primed:
                await self.edge(response=self.sent[prior], empty=True)
            await self.edge(empty=True)
            await self.edge(accept=uid)
            prior = uid
        return prior

    async def settle(self, uids):
        for uid in uids:
            await self.respond(uid, ready=True)

    async def cancel(self, uids, *, before):
        """Check reset propagation off-edge and cancel exactly the old debt."""
        uids = set(uids)
        assert uids == set(self.sampled) - self.done - self.dropped - self.cancelled
        assert before.rsp_id == 0  # The reset drive keeps this invalid response ID.
        asserted = await self.env.assert_reset(
            cancel_uids=tuple(self.uid_offset + uid for uid in sorted(uids)),
        )
        assert (asserted.after_cycle, asserted.rsp_id) == (before.after_cycle, before.rsp_id)
        assert asserted.reset and asserted.tx is None and not asserted.rsp_ready
        self.cancelled.update(uids)
        await self.edge(reset=True, ready=False, empty=True)
        released = await self.env.release_reset()
        assert not released.reset and released.tx is None and not released.rsp_ready
        return asserted

    def reconcile(self, order, *, scope=None):
        order = tuple(order)
        scope = set(self.sampled) if scope is None else set(scope)
        if SENTINEL_UID not in order:
            scope.discard(SENTINEL_UID)
        observed = tuple(uid for uid in self.accept_order if uid in scope and uid not in self.cancelled)
        compared = {
            uid for uid in observed
            if self.plans[uid].keys() == FIXED_VECTOR.keys()
        }
        receipt = Reconciled(
            order, observed, frozenset(compared), frozenset(self.done & scope),
            scope == (set(order) | ((self.dropped | self.cancelled) & scope)),
        )
        assert receipt.complete
        return receipt

    async def finish(self, order, *, drops=(), cancelled=()):
        """D: verify the service schedule, a fresh sentinel, and all 16 quiet IDs."""
        if self.last is not None:
            assert self.last.before.cycle - self.first_cycle < 256 + 128
        order = tuple(order)
        assert self.dropped == set(drops) and self.cancelled == set(cancelled)
        self.reconcile(order)
        await self.env.finish(timeout_cycles=0)
        await self.issue(SENTINEL_UID, 0)
        await self.respond(SENTINEL_UID, ready=True)
        quiet = tuple([
            (await self.probe(i, ready=True, empty=True)).before for i in range(16)
        ])
        await self.env.finish(timeout_cycles=0)
        receipt = self.reconcile((*order, SENTINEL_UID))
        print(f"UID base={self.uid_offset}; accept order={receipt.observed}; completed={sorted(receipt.settled)}; "
              f"dropped={sorted(self.dropped)}; cancelled={sorted(self.cancelled)}; "
              f"quiet edges={quiet[0].cycle}..{quiet[-1].cycle}")
        return receipt, quiet


async def accept_candidates(trace, order, *, candidates, previous=None,
                            same_group=None, preference=None, wait=0):
    """Check explicit contenders and record arbitration only on an actual fire."""
    candidates = set(candidates)
    for index, uid in enumerate(order):
        result = await trace.edge(accept=uid)
        txn_id = trace.plans[uid]["txnID"]
        assert txn_id in candidates
        trace.env.coverage.sample_arbitration_compared(
            result.before, candidates_before=candidates, matched=True,
            previous_accept=previous, previous_same_group=same_group if index == 0 else None,
            retained_preference=preference if index == 0 else None,
            waited_cycles=wait if index == 0 else 0,
        )
        previous = txn_id, frozenset(candidates)
        candidates.remove(txn_id)
    return previous


@pytest.mark.scenario("S-HINT-GATE")
async def test_hint_gate(stash_prefetcher_env):
    """From an empty leaf, offer distinct addresses for all four gate pairs.

    Drive each pair for one edge via Cycle(Hint), assigning a UID only to
    valid+enabled. In a second history retain qualified A under TX backpressure
    and pulse valid-but-disabled B before opening permission. Keep enable low
    through A's checked request acceptance, response consumption and quiet
    probe of the released ID. O1 checks each event against the input UID plan.
    O2 characterizes both gates and old UID progress during disable. Complete
    each qualified UID once and re-enable for D's new sentinel.
    """
    trace = Trace(stash_prefetcher_env)
    probes = []
    for uid, (valid, enabled) in enumerate(((False, False), (False, True), (True, False), (True, True))):
        addr = trace.base + 64 * uid
        hint = trace.hint(uid, 0) if valid and enabled else Hint(addr, valid=valid, enabled=enabled)
        edge = await trace.edge(hint=hint, empty=True)
        probes.append(edge.before)
        trace.candidate(edge.after, uid if valid and enabled else None)
    await trace.edge(accept=3)
    await trace.respond(3, ready=True)
    await trace.finish((3,))
    stash_prefetcher_env.coverage.sample_gate_reconciled(tuple(probes), receipt=trace.reconcile((3,)))

    trace = await trace.fresh()
    source = await trace.offer(trace.hint(4, 0))
    disabled = await trace.edge(hint=Hint(0x35000, enabled=False), ready=False)
    trace.candidate(disabled.before, 4)
    trace.candidate(disabled.after, 4)
    # The driver keeps both hint qualification bits low without a Hint.
    sent = await trace.edge(accept=4)
    completed = await trace.respond(4, ready=True)
    quiet = await trace.probe(sent.accepted.txn_id, ready=True, empty=True)
    window = (disabled.before, sent.before, completed.before, quiet.before)
    assert all(not edge.hint_enable for edge in window)
    await trace.finish((4,))
    stash_prefetcher_env.coverage.sample_disabled_hint_reconciled(
        source.before, *window, receipt=trace.reconcile((4,)), uid=4,
    )


@pytest.mark.scenario("S-HINT-STREAM")
async def test_hint_stream(stash_prefetcher_env):
    """From reset recovery and free entries, send aligned A and B on N and N+1.

    Keep parent TX permission open. In the control put an invalid B on N+1 and
    qualify it on N+2. Check sampled UIDs and actual TX/response handshakes,
    including the candidate after N. O1 requires two distinct UID terminals.
    Freeze O2's first possible A/B handshakes at N+1/N+2, or N+1/N+3 with the
    gap. A valid-edge detector loses B and a doubled bypass delivers A twice.
    Clear both through checked receipts and apply D without extra delivery.
    """
    trace = Trace(stash_prefetcher_env)
    for gap in (False, True):
        if gap:
            trace = await trace.fresh()
        first = await trace.offer(trace.hint(0, 0), ready=True)
        trace.candidate(first.after, 0)
        second = trace.hint(1, 1)
        a = await trace.edge(
            accept=0, hint=Hint(second.addr, valid=False) if gap else second,
        )
        if gap:
            trace.candidate(a.after, None)
            source = await trace.edge(hint=second, empty=True)
        else:
            source = a
        trace.candidate(source.after, 1)
        b = await trace.edge(accept=1)
        assert a.before.cycle == first.before.cycle + 1
        assert b.before.cycle == first.before.cycle + 2 + gap
        await trace.settle((0, 1))
        await trace.finish((0, 1))
        receipt = trace.reconcile((0, 1))
        stash_prefetcher_env.coverage.sample_hint_reconciled(first.before, a.before, receipt=receipt, uid=0, bypass=True)
        if not gap:
            stash_prefetcher_env.coverage.sample_hint_reconciled(
                source.before, b.before, receipt=receipt, uid=1, adjacent=first.before,
            )


@pytest.mark.scenario("S-HINT-BITS")
async def test_hint_bits(stash_prefetcher_env):
    """Use Cycle for five isolated qualified 64-bit leaf diagnostics.

    With an empty leaf before each hint, use 0, low-48 all ones, A =
    0x0000_0012_3456_7800, A with bit 0 flipped, and A with high 16 bits
    inverted. Compare the full sampled address to the input, then the accepted
    48-bit byte address to literal O2 values 0, 0xFFFF_FFFF_FFFF,
    0x0012_3456_7800, 0x0012_3456_7801, and 0x0012_3456_7800.
    These distinguish alignment and high-bit leakage. O1 requires each UID
    to complete exactly once before starting another. Apply D and keep system
    address and parent reconstruction in O3.
    """
    samples = (
        (0, 0), (0xFFFF_FFFF_FFFF, 0xFFFF_FFFF_FFFF),
        (0x0000_0012_3456_7800, 0x0012_3456_7800),
        (0x0000_0012_3456_7801, 0x0012_3456_7801),
        (0xFFFF_0012_3456_7800, 0x0012_3456_7800),
    )
    trace = Trace(stash_prefetcher_env)
    observations = []
    for uid, (raw, expected) in enumerate(samples):
        source = await trace.edge(hint=trace.hint(uid, 0, addr=raw, expected_addr=expected), empty=True)
        trace.candidate(source.after, uid)
        sent = await trace.edge(accept=uid)
        await trace.respond(uid, ready=True)
        observations.append((source.before, sent.before, uid))
    order = tuple(range(len(samples)))
    await trace.finish(order)
    receipt = trace.reconcile(order)
    for source, sent, uid in observations:
        stash_prefetcher_env.coverage.sample_hint_reconciled(
            source, sent, receipt=receipt, uid=uid,
            bit_control=observations[2] if uid in (3, 4) else None,
        )


@pytest.mark.scenario("S-QUEUE-HOLD")
async def test_queue_hold(stash_prefetcher_env):
    """Build 16 checked TX accepts with parent responses held back.

    Submit distinct aligned hints to reach 0, 1, 15, and 16 queued UIDs.
    Insert idle stretches at 1 and 15. In the 15-item control consume one old
    receipt on N and omit any new hint at N+1. Compare actual input samples,
    response consumes, and first and subsequent TX accepts during one-slot
    service. O1 prohibits any new TX prior to release or harm to the original
    debts. O2 predicts exactly one old head removed per opportunity and every
    tail retained in FIFO order. Drain all UIDs, including the originals, and
    use D to detect losses or extra delivery.
    """
    trace = Trace(stash_prefetcher_env)
    for depth in (16, 15):
        if depth == 15:
            trace = await trace.fresh()
        await trace.fill_issued()
        order = tuple(range(20, 20 + depth))
        samples = []
        for index, uid in enumerate(order):
            prior = order[:index]
            if index in (1, 15):
                for _ in range(3):
                    idle = await trace.edge(empty=True)
                    trace.candidate(idle.after, None)
                    samples.append((idle.before, prior, set()))
            queued = await trace.queue(uid)
            trace.candidate(queued.after, None)
            samples.append((queued.before, prior, set()))

        await trace.probe(15, owned=True, empty=True)
        released = await trace.edge(response=trace.sent[0], empty=True)
        trace.candidate(released.after, None)
        allocated = await trace.edge(empty=True)
        trace.candidate(allocated.after, order[0])
        samples.append((allocated.before, order, {0}))
        await trace.edge(accept=order[0])
        last = await trace.release_queue(order[0], order[1:])
        await trace.settle((last, *range(1, 16)))
        await trace.finish((*range(16), *order))

        receipt = trace.reconcile(order, scope=order)
        for edge, prior, free in samples:
            stash_prefetcher_env.coverage.sample_queue_reconciled(
                edge, queued_before=prior, free_before=free, receipt=receipt,
            )


@pytest.mark.scenario("S-HINT-BITS", "S-QUEUE-HOLD")
@pytest.mark.parametrize("raw", (False, True), ids=("aligned", "raw-leaf"))
async def test_address_transport_all_entries_and_queue_slots(stash_prefetcher_env, raw):
    """Carry distinct complementary words through every entry and a full queue.

    The aligned control uses the representative leaf domain. The raw pair
    changes only byte offsets and checks the established low-48-bit diagnostic,
    whose production address legality remains OPEN. Addresses and FIFO order
    come from the input plan, never from the sampled request or a storage index.
    """
    trace = Trace(stash_prefetcher_env)
    issued = tuple(range(16))
    queued = tuple(range(16, 32))
    line_mask = 0xFFFF_FFFF_FFC0

    for invert in (False, True):
        if invert:
            trace = await trace.fresh()
        plans = {}
        for uid in (*issued, *queued):
            line_address = 0xAAAA_AAAA_A000 | (uid << 6)
            if invert:
                line_address ^= line_mask
            offset = (uid ^ (0x3F if invert else 0)) if raw else 0
            address = line_address | offset
            plans[uid] = trace.hint(uid, uid if uid in issued else 0, addr=address)
        assert len({hint.addr for hint in plans.values()}) == len(plans)

        for uid in issued:
            offered = await trace.edge(hint=plans[uid], empty=True)
            trace.candidate(offered.after, uid)
            accepted = await trace.edge(accept=uid)
            assert accepted.before.cycle == offered.before.cycle + 1

        for uid in queued:
            held = await trace.edge(hint=plans[uid], empty=True)
            trace.candidate(held.after, None)

        await trace.probe(15, owned=True, empty=True)
        last = await trace.release_queue(0, queued)
        await trace.settle((last, *issued[1:]))
        await trace.finish((*issued, *queued))

    # Check reset after settlement, including the second physical storage pattern.
    quiet = await trace.edge(empty=True)
    await trace.cancel((), before=quiet.after)


@pytest.mark.scenario("S-RESET-RESTART")
async def test_reset_after_deasserted_start(stash_prefetcher_native_dut):
    """Quiescent startup evaluation followed by normal local reset and service."""
    from suites.cache.l2.testbenches.stash_prefetcher.env import environment

    async with environment(stash_prefetcher_native_dut, deasserted_start=True) as agent:
        trace = Trace(agent)
        idle = await trace.edge(ready=False, empty=True)
        assert not idle.before.rsp_ready and not idle.after.rsp_ready
        await trace.issue(1, 0)
        await trace.respond(1)
        await trace.finish((1,))


@pytest.mark.scenario("S-QUEUE-SWAP")
async def test_queue_swap(stash_prefetcher_env):
    """With 16 checked accepts held, build one or 15 distinct queued hints.

    Consume one old receipt on N. Add fresh tail X at N+1 and compare with the
    same parent service history without X. Inspect actual N response, N+1
    sampled input and stable candidate, then release one slot at a time and
    compare actual TX identities. O1 preserves every previously accepted UID
    and other response qualifications. O2 requires old head first, X once
    after every old item, and no X in the control. Close every owed receipt
    and apply D to expose early X, a lost head, or a missing tail.
    """
    trace = Trace(stash_prefetcher_env)
    for depth, append in ((1, False), (1, True), (15, False), (15, True)):
        if depth != 1 or append:
            trace = await trace.fresh()
        await trace.fill_issued()
        queued = tuple(range(20, 20 + depth))
        for uid in queued:
            await trace.queue(uid)
        release = await trace.edge(response=trace.sent[0], empty=True)
        trace.candidate(release.after, None)
        tail = 40
        swap = await trace.edge(hint=trace.hint(tail, 0) if append else None, empty=True)
        assert swap.before.cycle == release.before.cycle + 1
        trace.candidate(swap.after, queued[0])
        await trace.edge(accept=queued[0])
        await trace.probe(15, owned=True, empty=True)
        order = (*queued, tail) if append else queued
        last = await trace.release_queue(queued[0], order[1:])
        await trace.settle((last, *range(1, 16)))
        await trace.finish((*range(16), *order))
        stash_prefetcher_env.coverage.sample_queue_reconciled(
            swap.before, queued_before=queued, free_before={0},
            previous=release.before, receipt=trace.reconcile(order, scope=order),
        )


@pytest.mark.scenario("S-QUEUE-FULL")
async def test_queue_full(stash_prefetcher_env):
    """Build 16 checked accepts plus 16 aligned queued hints Q0 through Q15.

    Hold parent responses while building the history. Inject distinct X on
    an edge without release, on the first old receipt's consume edge N, or
    at N+1. Add a separate append sequence spanning more than one pointer
    turn before any service. Observe sampled hints and actual one-slot
    release/accept order. Predeclare candidate drops from frozen O2 lists:
    Q1 through Q15 then X for the first two branches, Q0 through Q15 then
    X for N+1, and the last 16 queued UIDs for the wrap branch. O1 preserves
    previously accepted work and forbids TX for dropped UIDs. Settle every
    survivor and original receipt and apply D. Production overwrite policy
    and reachability remain in O3.
    """
    trace = Trace(stash_prefetcher_env)
    for mode in ("replace", "release", "next", "wrap"):
        if mode != "replace":
            trace = await trace.fresh()
        await trace.fill_issued()
        queued = tuple(range(20, 36))
        for uid in queued:
            await trace.queue(uid)
        previous = None
        if mode == "next":
            previous = (await trace.edge(response=trace.sent[0], empty=True)).before
            x = await trace.queue(36)
            order, drops = (*queued, 36), ()
            primed = True
        elif mode == "release":
            x = await trace.edge(hint=trace.hint(36, 0), response=trace.sent[0], empty=True, drops=(20,))
            trace.candidate(x.after, None)
            order, drops = (*queued[1:], 36), (20,)
            primed = True
        else:
            count = 20 if mode == "wrap" else 1
            for i in range(count):
                x = await trace.queue(36 + i, drops=(20 + i,))
            order = tuple(range(20 + count, 36 + count))
            drops = tuple(range(20, 20 + count))
            primed = False
        if mode == "next":
            trace.candidate(x.after, order[0])
            await trace.edge(accept=order[0])
            last = await trace.release_queue(order[0], order[1:])
        else:
            last = await trace.release_queue(0, order, primed=primed)
        await trace.settle((last, *range(1, 16)))
        await trace.finish((*range(16), *order), drops=drops)
        stash_prefetcher_env.coverage.sample_queue_reconciled(
            x.before, queued_before=queued, free_before={0} if mode == "next" else set(),
            previous=previous, receipt=trace.reconcile(order, scope=(*order, *drops)),
            rollover_checked=mode == "wrap",
        )


@pytest.mark.scenario("S-ID-ALLOC")
async def test_id_alloc(stash_prefetcher_env):
    """Issue distinct aligned hints until 16 checked requests are in flight.

    Check full IDs including 0, 7, 8, and 15 at actual accepts. With no
    backlog, use old receipts to create one free entry and, in a separate
    history, entries 2 and 11. Offer one distinguishable hint and inspect
    the actual address/ID on the acceptance edge. O1 verifies uniqueness and
    that other in-flight IDs remain owned. O2 characterizes the local 0-15
    encoding and chooses the lone free ID or 2 over 11. Valid full-width
    responses must retire only their own UIDs. Settle them and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    for free in ((15,), (2, 11)):
        if len(free) == 2:
            trace = await trace.fresh()
        await trace.fill_issued()
        assert tuple(trace.sent[uid].txn_id for uid in range(16)) == tuple(range(16))
        await trace.settle(free)
        sent = await trace.issue(20, min(free))
        assert sent.accepted.generation == 2
        await trace.settle((20, *(uid for uid in range(16) if uid not in free)))
        await trace.finish((*range(16), 20))
        stash_prefetcher_env.coverage.sample_entry_compared(sent.before, free_before=free, same_uid_matched=True)


@pytest.mark.scenario("S-ID-REUSE")
async def test_id_reuse(stash_prefetcher_env):
    """Build checked TX debt with no queued or unissued hints.

    Compare all 16 occupied with ID 7 already free and every other entry
    issued. On N submit a distinct qualified X while returning the checked
    old ID 0 receipt and keeping TX permission open. Use one before snapshot
    for sampled X and the actual old consume. Compare the stable candidate and
    the actual accept: O2 expects (ID 0, N+2 earliest) when full and (ID 7,
    N+1 earliest) otherwise. O1 rejects premature ID reuse, loss of X, or damage
    to other debts. Clear each UID under its actual receipt and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    for free in ((), (7,)):
        if free:
            trace = await trace.fresh()
        await trace.fill_issued()
        await trace.settle(free)
        uid = 20
        release = await trace.edge(
            hint=trace.hint(uid, 7 if free else 0), response=trace.sent[0], empty=True,
        )
        trace.candidate(release.after, uid if free else None)
        delayed = None if free else await trace.edge(empty=True)
        if delayed is not None:
            trace.candidate(delayed.after, uid)
        sent = await trace.edge(accept=uid)
        assert sent.before.cycle - release.before.cycle == (1 if free else 2)
        await trace.settle((uid, *(i for i in range(1, 16) if i not in free)))
        await trace.finish((*range(16), uid))
        stash_prefetcher_env.coverage.sample_reuse_compared(
            release.before, release.after, sent.before, free_before=free,
            same_uid_matched=True, queued_before=(),
            next_stable=None if delayed is None else delayed.after,
        )


@pytest.mark.scenario("S-ID-REPEAT")
async def test_id_repeat(stash_prefetcher_env):
    """Accept an aligned A and hold its receipt while a second UID is offered.

    Repeat A, change the low address bits to another aligned address, and
    use a raw Cycle diagnostic changing only the high 16 bits in separate
    branches. Keep at most one unissued hint so actual accepts identify UIDs
    even for equal 48-bit addresses. O1 checks separate full ID ownership
    and two exact handshakes from the timed inputs. O2 characterizes local
    non-coalescing and truncation. Respond to the newer receipt first, prove
    the older still qualifies, then clear it and apply D. System merging and
    address legality remain in O3.
    """
    base = 0xB040
    trace = Trace(stash_prefetcher_env)
    for raw in (base, base + 64, base | (0xABCD << 48)):
        if raw != base:
            trace = await trace.fresh()
        first = await trace.issue(0, 0, addr=base)
        if raw < (1 << 48):
            second_hint = await trace.offer(trace.hint(1, 1, addr=raw), ready=True)
        else:
            second_hint = await trace.edge(hint=trace.hint(1, 1, addr=raw, expected_addr=base), empty=True)
        trace.candidate(second_hint.after, 1)
        second = await trace.edge(accept=1)
        await trace.respond(1, ready=True)
        await trace.probe(0, owned=True, empty=True)
        await trace.respond(0, ready=True)
        await trace.finish((0, 1))
        stash_prefetcher_env.coverage.sample_alias_reconciled(
            (trace.sampled[0], first.before, 0), (second_hint.before, second.before, 1),
            receipt=trace.reconcile((0, 1)), owned_at_second_accept={0},
        )


@pytest.mark.scenario("S-TX-WAIT")
async def test_tx_wait(stash_prefetcher_env):
    """Compare idle, one stalled candidate, and 16 issued outstanding UIDs.

    The parent withholds TX permission while a single candidate is displayed.
    Probe its full ID with invalid response and add enough qualified hints
    in a diagnostic branch to create a high-group candidate during the stall.
    Read before/after candidates and response qualification, then compare
    the actual candidate on the first permitted acceptance edge. O1 separates
    idle from full debt, display from acceptance, and acceptance from consume.
    O2 characterizes any change of displayed choice. Settle every unselected
    candidate and original debt; forbid unseen dispatch and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    idle = await trace.probe(0, ready=False, empty=True)
    trace.candidate(idle.after, None)
    stash_prefetcher_env.coverage.sample_wait_compared(
        idle.before, pending_before=set(), sent_before=set(), matched=True,
    )

    await trace.offer(trace.hint(0, 0))
    for _ in range(3):
        blocked = await trace.probe(0, ready=False)
        trace.candidate(blocked.before, 0)
        trace.candidate(blocked.after, 0)
    assert not trace.accept_order
    stash_prefetcher_env.coverage.sample_wait_compared(
        blocked.before, pending_before={0}, sent_before=set(), matched=True,
    )
    released = await trace.edge(accept=0, response=ResponseProbe(0))
    assert released.before.tx == blocked.before.tx
    assert not released.before.rsp_ready and released.after.rsp_ready
    assert released.after.tx is None
    await trace.respond(0)
    await trace.finish((0,))
    stash_prefetcher_env.coverage.sample_wait_compared(
        released.before, pending_before={0}, sent_before=set(), matched=True,
        previous=blocked.before, receipt=trace.reconcile((0,)),
    )

    # Add the high group while the parent withholds permission throughout.
    trace = await trace.fresh()
    for uid in range(8):
        await trace.offer(trace.hint(uid, uid))
    add_high = await trace.offer(trace.hint(8, 8))
    trace.candidate(add_high.before, 0)
    trace.candidate(add_high.after, 8)
    reselected = await trace.probe(8, ready=False)
    trace.candidate(reselected.before, 8)
    trace.candidate(reselected.after, 8)
    await trace.edge(accept=8, response=ResponseProbe(8))
    assert trace.accept_order == [8]
    await trace.probe(0, ready=False)
    await trace.probe(8, owned=True, ready=False)
    order = (8, *range(8))
    for uid in range(8):
        await trace.edge(accept=uid)
    await trace.settle(order)
    await trace.finish(order)
    stash_prefetcher_env.coverage.sample_wait_compared(
        reselected.before, pending_before=set(order), sent_before=set(), matched=True,
        previous=add_high.before,
    )

    trace = await trace.fresh()
    await trace.fill_issued()
    for txn_id in range(16):
        full = await trace.probe(txn_id, owned=True, ready=False, empty=True)
        trace.candidate(full.after, None)
    assert not trace.done
    stash_prefetcher_env.coverage.sample_wait_compared(
        full.before, pending_before=set(),
        sent_before={receipt.txn_id for receipt in trace.sent.values()}, matched=True,
    )
    await trace.settle(reversed(range(16)))
    await trace.finish(range(16))


@pytest.mark.scenario("S-ARB-GROUP")
async def test_arb_group(stash_prefetcher_env):
    """Use port histories to create both groups while parent TX is blocked.

    From reset build candidates 0-15 and measure accepted groups with both
    still eligible. Separately issue/release old receipts per the spec to
    rebuild the same {0,8} after a low-only or high-only last accept, then
    grant one edge. At each real handshake check full ID, address, and
    membership in the predeclared candidates. O2 predicts high/low/high
    while both qualify and the matching same-group history preference for
    {0,8}. The paired histories distinguish fixed priority and unconditional
    rotation. O1 preserves every unselected UID. Drain and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    for uid in range(16):
        await trace.offer(trace.hint(uid, uid))
    alternating = tuple(uid for low in range(8) for uid in (low + 8, low))
    await accept_candidates(trace, alternating, candidates=range(16))
    await trace.settle(alternating)
    await trace.finish(alternating)

    for previous_high in (False, True):
        trace = await trace.fresh()
        await trace.fill_issued(8)
        initial = list(range(8))
        if previous_high:
            old = 8
            old_edge = await trace.issue(old, 8)
            await trace.settle((0, old))
        else:
            await trace.settle((0,))
            old = 16
            old_edge = await trace.issue(old, 0)
            await trace.offer(trace.hint(18, 8))
            await trace.respond(old)
        previous_id = old_edge.accepted.txn_id
        stash_prefetcher_env.coverage.sample_arbitration_compared(
            old_edge.before, candidates_before={previous_id}, matched=True,
        )
        initial.append(old)
        await trace.offer(trace.hint(17, 0))
        if previous_high:
            await trace.offer(trace.hint(18, 8))
        contested = (18, 17) if previous_high else (17, 18)
        trace.candidate(trace.last.after, contested[0])
        await accept_candidates(
            trace, contested, candidates={0, 8}, previous=(previous_id, {previous_id}),
        )
        await trace.settle((*contested, *range(1, 8)))
        await trace.finish((*initial, *contested))


@pytest.mark.scenario("S-ARB-HISTORY")
async def test_arb_history(stash_prefetcher_env):
    """Compare {0,1} rebuilt with 1 already pending or absent at old 0's TX.

    Release old 0 via its checked receipt and refill 0 under backpressure.
    Insert 0 or 3 wait edges before permission. Check before/after choice
    and actual accepted IDs/addresses against frozen O2 orders 1 then 0
    and 0 then 1. Include single-0 fallback after accepting 1, the 8/9
    mirror with low entries held issued, and competing groups in the
    specification's 0 then 8 then 1 sequence. O1 checks same-source accepts
    and retention, including across an intervening other-group accept.
    Drain all UIDs and apply D. A stored choice invalidating on its own
    remains a separate reachability gap.
    """
    trace = Trace(stash_prefetcher_env)
    for base in (0, 8):
        for retained, wait in ((False, 0), (True, 0), (True, 3)):
            if base or retained:
                trace = await trace.fresh()
            await trace.fill_issued(base)
            await trace.offer(trace.hint(16, base))
            if retained:
                await trace.offer(trace.hint(17, base + 1))
            old = await trace.edge(accept=16)
            assert old.accepted.txn_id == base
            if not retained:
                await trace.offer(trace.hint(17, base + 1))
            await trace.respond(16)
            await trace.offer(trace.hint(18, base))
            order = (17, 18) if retained else (18, 17)
            trace.candidate(trace.last.after, order[0])
            for _ in range(wait):
                blocked = await trace.edge(ready=False)
                trace.candidate(blocked.before, order[0])
                trace.candidate(blocked.after, order[0])
            prior = (base, {base, base + 1} if retained else {base})
            first = await accept_candidates(
                trace, order[:1], candidates={base, base + 1}, previous=prior, same_group=prior,
                preference=base + 1 if retained else None, wait=wait,
            )
            # The first checked handshake is also the same-group history
            # for the remaining contender's acceptance.
            await accept_candidates(
                trace, order[1:], candidates=first[1] - {first[0]},
                previous=first, same_group=first,
            )
            await trace.settle((*order, *range(base)))
            await trace.finish((*range(base), 16, *order))

    trace = await trace.fresh()
    await trace.fill_issued(8)
    await trace.settle((0, 1))
    for uid, txn_id in ((16, 0), (17, 1), (18, 8)):
        await trace.offer(trace.hint(uid, txn_id))
    first = await accept_candidates(trace, (16,), candidates={0, 1, 8}, previous=(7, {7}))
    await trace.respond(16)
    await trace.offer(trace.hint(19, 0))
    second = await accept_candidates(trace, (18,), candidates={0, 1, 8}, previous=first)
    await accept_candidates(
        trace, (17, 19), candidates={0, 1}, previous=second,
        same_group=first, preference=1,
    )
    await trace.settle((18, 17, 19, *range(2, 8)))
    await trace.finish((*range(8), 16, 18, 17, 19))


@pytest.mark.scenario("S-RSP-CONCURRENT")
async def test_rsp_concurrent(stash_prefetcher_env):
    """Hold checked A in flight and create a distinct new candidate B.

    At B's permitted TX edge use A's checked receipt on the response channel.
    In the paired history present an early B diagnostic at that edge instead.
    From one before snapshot check acceptance of B and consume of A in the
    legal branch, and only acceptance of B in the diagnostic. Check after
    qualification and full-ID probes for the counterpart and a bystander.
    O1 evaluates the two events against the same old ledger, so mutually
    exclusive processing or acceptance before response evaluation fails.
    O2 covers exact ready propagation. Complete residual debt and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    for legal in (True, False):
        if not legal:
            trace = await trace.fresh()
        await trace.fill_issued(2)
        await trace.offer(trace.hint(2, 2))
        old, other, new = 0, 1, 2
        response = trace.sent[old] if legal else ResponseProbe(new, valid=True)
        concurrent = await trace.edge(accept=new, response=response)
        assert concurrent.before.rsp_fire is legal
        assert concurrent.after.rsp_ready is not legal
        new_probe = await trace.probe(new, owned=True, empty=True)
        await trace.probe(old, owned=not legal, empty=True)
        await trace.probe(other, owned=True, empty=True)
        await trace.respond(new)
        if not legal:
            await trace.respond(old)
        await trace.respond(other)
        await trace.finish((old, other, new))
        if legal:
            stash_prefetcher_env.coverage.sample_concurrent_compared(
                concurrent.before, concurrent.after, new_probe.before,
                old_uid_consumed=concurrent.completed is response,
                new_uid_accepted=concurrent.accepted is trace.sent[new],
            )


@pytest.mark.scenario("S-RSP-DUP")
async def test_rsp_dup_before_reissue(stash_prefetcher_env):
    """Retire A normally, then probe the same full ID before any reuse.

    Allocate a distinct B to that ID with TX blocked and repeat the valid
    probe while B is still unissued. Compare before.rsp_ready/rsp_fire,
    after.rsp_ready and checked receipts. O1 distinguishes UID generations.
    O2 rejects either diagnostic, with no delayed effect when B accepts.
    Accept B after withdrawing the probe, confirm fresh ownership and only
    then consume through B's receipt. Check other debts and apply D. Responses
    with equal bits after actual reissue require the parent contract in O3.
    """
    trace = Trace(stash_prefetcher_env)
    await trace.fill_issued(2)
    old = trace.sent[0]
    await trace.respond(0)
    await trace.probe(old.txn_id, valid=True, empty=True)
    await trace.probe(1, owned=True, empty=True)

    await trace.offer(trace.hint(2, 0))
    duplicate = await trace.probe(old.txn_id, valid=True)
    trace.candidate(duplicate.before, 2)
    trace.candidate(duplicate.after, 2)
    sent = await trace.edge(accept=2)
    assert not sent.before.rsp_valid and not sent.before.rsp_ready and sent.after.rsp_ready
    fresh = sent.accepted
    assert fresh.uid != old.uid and fresh.epoch == old.epoch
    assert fresh.generation == old.generation + 1 and fresh.txn_id == old.txn_id
    await trace.probe(fresh.txn_id, owned=True, empty=True)
    await trace.respond(2)
    await trace.probe(1, owned=True, empty=True)
    await trace.respond(1)
    await trace.finish((0, 1, 2))


@pytest.mark.scenario("S-RSP-SOURCE")
async def test_rsp_source_receipt_ownership(stash_prefetcher_env):
    """Use checked native TX accepts as the parent stand-in's response source.

    Record full ID and valid from first presentation through actual
    before.rsp_fire and compare completed to the selected older receipt.
    O1 uses predeclared source scheduling and the checked acceptance ledger.
    Positive paths settle each UID once and apply D. Use separate facility
    controls for a candidate passed as a receipt, a duplicate schedule, and
    an ID change on a held response in a synthetic waiting history. Those
    controls check source authorization and valid/ID stability without
    contributing native functional results. Real parent hold rules stay O3.
    """
    trace = Trace(stash_prefetcher_env)
    first = await trace.issue(0, 0x000)
    second = await trace.issue(1, 0x001)
    for uid, txn_id, accepted in ((1, 0x001, second), (0, 0x000, first)):
        # The response ID may already qualify with valid low. Only the
        # following presentation of the actual accepted receipt consumes it.
        invalid = await trace.probe(txn_id, owned=True, empty=True)
        presented = await trace.respond(uid)
        assert accepted.before.cycle < invalid.before.cycle
        assert presented.before.cycle == invalid.before.cycle + 1
        assert (presented.before.rsp_valid, presented.before.rsp_id) == (True, txn_id)
        assert presented.before.rsp_fire and presented.completed is accepted.accepted
        assert (presented.after.rsp_id, presented.after.rsp_ready) == (txn_id, False)
        await trace.probe(txn_id, empty=True)
        if uid == 1:
            await trace.probe(0x000, owned=True, empty=True)
    await trace.finish((0, 1))


@pytest.mark.scenario("S-PROGRESS-DRAIN")
async def test_progress_drain(stash_prefetcher_env):
    """Fill the leaf with 16 allocated UIDs and up to 16 queued distinct hints.

    Make issued and unissued histories under a finite planned parent stall.
    Stop new hints, restore TX permission, and drive only checked older
    receipts on the declared response schedule. Track actual sampled inputs,
    acceptance edges and consume edges. Use O1 to reconcile every survivor
    from that history and O2 for any declared local retention strategy.
    The facility-only replay omitting the final response must fail the debt
    check even with quiet TX. Close real work, sentinel and quiet probes
    within D; the controlled schedule supplies no system time bound.
    """
    queue_order = tuple(range(20, 36))
    trace = Trace(stash_prefetcher_env)
    for unissued in (False, True):
        if unissued:
            trace = await trace.fresh()
        if unissued:
            for uid in range(16):
                await trace.offer(trace.hint(uid, uid))
            initial = tuple(uid for low in range(8) for uid in (low + 8, low))
            for uid in queue_order:
                blocked = await trace.offer(trace.hint(uid, 0))
                trace.candidate(blocked.before, 8)
                trace.candidate(blocked.after, 8)
            recovery = trace.last.before.cycle + 1
            await accept_candidates(trace, initial, candidates=range(16))
        else:
            await trace.fill_issued()
            initial = tuple(range(16))
            for uid in queue_order:
                await trace.queue(uid)
            recovery = trace.last.before.cycle + 1
        last = await trace.release_queue(0, queue_order)
        await trace.settle((*range(1, 16), last))
        assert trace.last.before.cycle - recovery < 128
        receipt, quiet = await trace.finish((*initial, *queue_order))
        stash_prefetcher_env.coverage.sample_drain_reconciled(
            receipt=receipt, max_allocated=16, max_queued=16, sentinel_uid=1000, quiet_probes=quiet,
        )


@pytest.mark.scenario("S-RESET-CANCEL")
async def test_reset_cancel(stash_prefetcher_env):
    """Create idle, queued, unissued, issued, and mixed histories via the API.

    Use a checked issued ID 0 for response-ready diagnostics where applicable
    and capture before the reset assertion and after its stable propagation
    in the same inter-edge interval via the agent. Provide all old outstanding
    UIDs as the cancellation plan. O2 predicts request valid and old ready
    falling before the next rising edge; O1 prohibits stale TX/consume after
    release. For a control, service the same history without reset. Cancelled
    UIDs stay cancelled, and new work completes once before D's quiet window.
    """
    trace = Trace(stash_prefetcher_env)
    for mode in ("idle", "queued", "pending", "issued", "mixed"):
        for reset in (True, False):
            if mode != "idle" or not reset:
                trace = await trace.fresh()
            issued = {
                "idle": (), "queued": tuple(range(16)), "pending": (),
                "issued": (0,), "mixed": tuple(range(16)),
            }[mode]
            await trace.fill_issued(len(issued))
            queued = (20, 21) if mode in ("queued", "mixed") else ()
            for uid in queued:
                await trace.queue(uid, txn_id=1)
            pending = ()
            completed = ()
            if mode == "mixed":
                await trace.respond(1)
                allocated = await trace.edge(ready=False, empty=True)
                trace.candidate(allocated.after, 20)
                completed, pending, queued = (1,), (20,), (21,)
            if mode == "pending":
                await trace.offer(trace.hint(20, 0))
                pending = (20,)

            owned = tuple(uid for uid in issued if uid not in completed)
            before = await trace.probe(0, owned=0 in owned, empty=not pending)
            trace.candidate(before.before, pending[0] if pending else None)
            trace.candidate(before.after, pending[0] if pending else None)

            if reset:
                cancel = (*owned, *pending, *queued)
                asserted = await trace.cancel(cancel, before=before.after)
                for txn_id in range(16):
                    await trace.probe(txn_id, ready=True, empty=True)
                receipt, _ = await trace.finish(completed, cancelled=cancel)
                stash_prefetcher_env.coverage.sample_reset_reconciled(
                    before.after, asserted, queued_before=queued,
                    pending_before={trace.plans[uid]["txnID"] for uid in pending},
                    sent_before=owned, receipt=receipt,
                )
            else:
                if pending:
                    await trace.edge(accept=pending[0])
                if queued:
                    last = await trace.release_queue(pending[0] if pending else 1, queued)
                    await trace.settle((last, *(uid for uid in owned if uid != 1)))
                else:
                    await trace.settle((*owned, *pending))
                await trace.finish((*issued, *pending, *queued))


@pytest.mark.scenario("S-RESET-HINT")
async def test_reset_hint(stash_prefetcher_env):
    """Drive qualified A during reset and withdraw before release.

    In the paired history hold distinct B from reset through the first
    recovered edge. Use the agent reset-release transaction to preserve the
    held hint. Sample actual reset-active edges and that first
    recovered edge, then TX and responses. O1 admits only B at the first
    recovered edge, and O2 characterizes reset gating. A must never issue; B
    must issue and consume once, with no latent extra delivery. Apply D.
    """
    trace = Trace(stash_prefetcher_env)
    for held in (False, True):
        if held:
            trace = await trace.fresh()
        await stash_prefetcher_env.assert_reset()
        hint = trace.hint(int(held), 0)
        asserted = await trace.edge(hint=hint, ready=False, reset=True, empty=True)
        assert (asserted.before.hint_addr, asserted.before.hint_valid, asserted.before.hint_enable) == (
            hint.addr, True, True,
        )
        driven = hint if held else None
        released = await stash_prefetcher_env.release_reset(held_hint=driven)
        assert released.after_cycle == asserted.before.cycle
        assert not released.reset and released.tx is None
        first = await trace.edge(hint=driven, ready=False, empty=True)
        order = (1,) if held else ()
        trace.candidate(first.after, 1 if held else None)
        if held:
            await trace.edge(accept=1)
            await trace.respond(1)
        receipt, _ = await trace.finish(order)
        stash_prefetcher_env.coverage.sample_reset_hint_reconciled(
            asserted.before, first.before, new_hint_uid=1 if held else None, receipt=receipt,
        )


@pytest.mark.scenario("S-RESET-RESTART")
async def test_reset_restart(stash_prefetcher_env):
    """Build a low-only accept history with a checked old ID still in flight.

    Cancel old debt via reset, then probe the old ID before reissue with
    invalid and single-edge valid responses. Compare with a clean reset and
    rebuild the same dual-group candidates with TX blocked. Inspect the
    first actual TX accept and its payload when both groups qualify. O2
    expects the same initial high-group choice, even after the old low
    preference. O1 requires no stale qualification or consume and uses only
    new checked receipts for new UID terminals. Allow legal reuse and apply
    D; post-reissue old-copy filtering is still an O3 responsibility.
    """
    trace = Trace(stash_prefetcher_env)
    for warm in (False, True):
        old = None
        cancelled = ()
        if warm:
            trace = await trace.fresh()
            old = (await trace.issue(0, 0)).accepted
            before = await trace.probe(0, owned=True, empty=True)
            cancelled = (0,)
            await trace.cancel(cancelled, before=before.after)

        old_probe = await trace.probe(0, empty=True)
        await trace.probe(0, valid=True, empty=True)
        for txn_id in range(9):
            await trace.offer(trace.hint(20 + txn_id, txn_id))
        trace.candidate(trace.last.after, 28)
        first = await trace.edge(accept=28)
        order = (28, *range(20, 28))
        await accept_candidates(trace, order[1:], candidates=range(8))
        if warm:
            reused = trace.sent[20]
            assert reused.txn_id == old.txn_id and reused.uid != old.uid
            assert reused.epoch == old.epoch + 1 and reused.generation == 1
        await trace.settle(order)
        receipt, _ = await trace.finish(order, cancelled=cancelled)
        if warm:
            stash_prefetcher_env.coverage.sample_restart_compared(
                old_probe.before, first.before, candidates_before=set(range(9)),
                cancelled_ids={old.txn_id}, resent_before_probe=set(),
                matched=True, receipt=receipt,
            )


@pytest.mark.scenario("S-HINT-BITS", "S-TX-PAYLOAD")
async def test_hint_address_directional_toggles(stash_prefetcher_env):
    """Reuse every physical ID through 0 -> all ones -> 0 addresses.

    Fill all 16 entries once, then free and reuse one ID at a time. The same
    slot must accept the complementary 48-bit address and then zero again,
    exercising both directions of every address toggle bit while Trace checks
    the complete payload, full ID, actual handshakes, response ownership, and
    D. Fixed request attributes and fixed ID-slot bits are intentionally not
    treated as stimulus-controlled values.
    """
    trace = Trace(stash_prefetcher_env)
    low_uid = tuple(range(16))
    high_uid = tuple(range(20, 36))
    zero_uid = tuple(range(40, 56))
    all_ones = (1 << 48) - 1
    order = list(low_uid)

    for txn_id in range(16):
        await trace.issue(txn_id, txn_id, addr=0)
    assert tuple(trace.sent[uid].txn_id for uid in low_uid) == tuple(range(16))

    for txn_id in range(16):
        await trace.respond(low_uid[txn_id])
        high_hint = trace.hint(high_uid[txn_id], txn_id, addr=all_ones)
        high_source = await trace.edge(hint=high_hint, empty=True)
        trace.candidate(high_source.after, high_uid[txn_id])
        high = await trace.edge(accept=high_uid[txn_id])
        assert high.accepted.txn_id == txn_id
        await trace.respond(high_uid[txn_id])
        zero = await trace.issue(zero_uid[txn_id], txn_id, addr=0)
        assert zero.accepted.txn_id == txn_id
        order.extend((high_uid[txn_id], zero_uid[txn_id]))

    await trace.settle(zero_uid)
    await trace.finish(tuple(order))


@pytest.mark.scenario("S-TX-PAYLOAD")
async def test_tx_payload_multiple_candidates(stash_prefetcher_env):
    """Extend the isolated API trajectory to two distinguishable aligned hints.

    After reset, use the hint stand-in to build both candidates with TX
    permission closed. Give one permitted edge, close permission, then reopen
    for the other UID. At each actual TX fire compare the 16 valid fields to
    the predeclared UID/address/full-ID pairs and fixed vector. O1 exposes
    cross-pairing and unexpected transfers on stalled edges. O2 supplies
    static IDs, address mapping, and constants. Use the model field-flip
    control at the same comparison point without granting native credit.
    Respond only to checked accepts, prove both complete once, and apply D.
    """
    trace = Trace(stash_prefetcher_env)
    first_uid, second_uid = 0, 1
    await trace.offer(trace.hint(first_uid, 0x000, addr=0x1234_5600))
    await trace.offer(trace.hint(second_uid, 0x001, addr=0x4321_2200))
    waiting = await trace.edge(ready=False)
    trace.candidate(waiting.before, first_uid)
    trace.candidate(waiting.after, first_uid)
    first = await trace.edge(accept=first_uid)
    assert first.before.cycle == waiting.before.cycle + 1

    blocked = await trace.probe(0x001, ready=False)
    trace.candidate(blocked.before, second_uid)
    trace.candidate(blocked.after, second_uid)
    assert trace.accept_order == [first_uid]
    second = await trace.edge(accept=second_uid)
    assert second.before.cycle == first.before.cycle + 2
    assert second.after.tx is None

    await trace.respond(second_uid)
    await trace.probe(0x000, owned=True, empty=True)
    await trace.respond(first_uid)
    await trace.finish((first_uid, second_uid))


@pytest.mark.scenario("S-RSP-MATCH")
async def test_rsp_match_out_of_order(stash_prefetcher_env):
    """Extend isolated matching to IDs 0 and 15 and a bystander.

    Obtain all three checked receipts using distinct aligned hints and hold
    responses until the target IDs are issued. Probe full ID 15 with
    valid=False, then consume ID 15 before ID 0 and check that the bystander
    stays eligible. Use before.rsp_ready/rsp_fire and completed on each
    edge, and check target qualification drops on after. O1 derives response
    ownership from the already checked ledger; O2 expects valid-independent
    ready. The sequencing exposes FIFO retirement and valid-gated ready.
    Consume each UID once and apply D. Response data/type remain outside
    the leaf observation.
    """
    trace = Trace(stash_prefetcher_env)
    await trace.fill_issued()
    await trace.probe(15, owned=True, empty=True)
    await trace.respond(15)
    await trace.probe(15, empty=True)
    await trace.probe(7, owned=True, empty=True)
    await trace.respond(0)
    await trace.probe(0, empty=True)
    await trace.probe(7, owned=True, empty=True)
    await trace.settle(range(1, 15))
    await trace.finish(range(16))


@pytest.mark.scenario("S-RSP-REJECT")
async def test_rsp_reject_unowned_pending_and_boundary_ids(stash_prefetcher_env):
    """Extend the signed high-bit probe history to both ID-domain boundaries.

    Issue distinct aligned hints through ID 15 and hold 0 and 15 in flight.
    Consume 14; probe it while unowned and again after allocating a distinct
    replacement while TX is blocked. Include full 0x010, 0xFFF, and i|0x800
    probes paired with exact owned 0 or 15. O1's full-width old ledger has no
    authority for these valid probes. O2 predicts before/after unready and
    zero consumes, distinguishing low-four-bit aliasing and candidate ownership.
    Prove pending work still accepts, then settle all genuine receipts,
    including the paired matches, and apply D. These are leaf diagnostics.
    """
    trace = Trace(stash_prefetcher_env)
    await trace.fill_issued(14)
    await trace.probe(14, valid=True, empty=True)
    await trace.offer(trace.hint(14, 14))
    pending = await trace.probe(14, valid=True)
    trace.candidate(pending.before, 14)
    trace.candidate(pending.after, 14)
    await trace.edge(accept=14)
    await trace.issue(15, 15)

    await trace.respond(14)
    await trace.probe(14, valid=True, empty=True)
    await trace.offer(trace.hint(16, 14))
    pending = await trace.probe(14, valid=True)
    trace.candidate(pending.before, 16)
    trace.candidate(pending.after, 16)
    await trace.edge(accept=16)
    for owned, rejected in ((0, (0x010, 0x800)), (15, (0xFFF, 0x80F))):
        for diagnostic in rejected:
            await trace.probe(diagnostic, valid=True, empty=True)
            await trace.probe(owned, owned=True, empty=True)
        await trace.respond(owned)
    await trace.settle((*range(1, 14), 16))
    await trace.finish((*range(16), 16))


@pytest.mark.scenario("S-RSP-EARLY")
async def test_rsp_early_held_to_next_edge(stash_prefetcher_env):
    """Extend the signed withdrawn/re-presented case with a held early response.

    Isolate one aligned candidate A. On its first TX accept N present a valid
    ResponseProbe of A's predeclared full ID. On N+1 keep the driven valid
    and ID unchanged by presenting the Accepted receipt from N. Compare
    both channels at N before, O2's ready transition at N after, and actual
    consume of A at N+1. O1 requires an older accept than its consume and
    forbids settling A at N or twice. Next probe invalid to see ready fall,
    complete the sentinel and apply D. The first edge is an early-response
    diagnostic rather than evidence of a legal production response.
    """
    trace = Trace(stash_prefetcher_env)
    for held in (True, False):
        if not held:
            trace = await trace.fresh()
        await trace.offer(trace.hint(0, 0))
        first = await trace.edge(accept=0, response=ResponseProbe(0, valid=True))
        assert (first.before.rsp_id, first.before.rsp_valid, first.before.rsp_ready) == (0, True, False)
        assert (first.after.rsp_id, first.after.rsp_ready) == (0, True)
        followups = []
        if not held:
            withdrawn = await trace.probe(0, owned=True, empty=True)
            followups.append(withdrawn.before)
        consumed = await trace.respond(0)
        assert consumed.before.cycle == first.before.cycle + (1 if held else 2)
        assert consumed.before.rsp_id == first.before.rsp_id
        followups.append(consumed.before)
        await trace.probe(0, empty=True)
        await trace.finish((0,))
        stash_prefetcher_env.coverage.sample_early_reconciled(
            first.before, first.after, tuple(followups),
            receipt=trace.reconcile((0,)), checked_release=consumed.completed is first.accepted,
        )


@pytest.mark.random
@pytest.mark.scenario("S-RSP-CONCURRENT")
async def test_random_mixed_owned_transactions(stash_prefetcher_env):
    """Randomize legal UID roles and response order around a three-way edge."""
    seed = int(os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1")))
    print(f"python_rng_seed={seed}")
    rng = random.Random(seed)
    old_uids = rng.sample(range(10, 80), 2)
    remaining_uids = [uid for uid in range(10, 80) if uid not in old_uids]
    queued_uid, new_uid = rng.sample(remaining_uids, 2)
    trace = Trace(stash_prefetcher_env)

    for txn_id, uid in enumerate(old_uids):
        await trace.issue(uid, txn_id)

    queued_hint = trace.hint(queued_uid, 2)
    offered = await trace.offer(queued_hint, ready=False)
    trace.candidate(offered.after, queued_uid)
    for _ in range(rng.randint(0, 2)):
        waiting = await trace.edge(ready=False)
        trace.candidate(waiting.after, queued_uid)

    response_uid = rng.choice(old_uids)
    response_receipt = trace.sent[response_uid]
    new_hint = trace.hint(new_uid, 3)
    concurrent = await trace.edge(
        hint=new_hint,
        accept=queued_uid,
        response=response_receipt,
        ready=True,
    )
    assert concurrent.before.tx_fire and concurrent.before.rsp_fire
    assert concurrent.accepted.uid == queued_uid
    assert concurrent.completed is response_receipt
    assert concurrent.sampled.uid == new_hint.uid
    trace.candidate(concurrent.after, new_uid)

    accepted_new = await trace.edge(accept=new_uid)
    assert accepted_new.accepted.uid == new_uid
    order = (*old_uids, queued_uid, new_uid)
    outstanding = [uid for uid in order if uid not in trace.done]
    rng.shuffle(outstanding)
    print(f"random response UID={response_uid}; remaining response order={outstanding}")
    await trace.settle(outstanding)
    await trace.finish(order)
