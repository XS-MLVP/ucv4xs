"""Index 29 mappings and their 14.1 native implementations.

Conventions for later implementation (verification spec: 端口事务和完成约定,
事务设施准入与证据, and index 29 traceability table):
* Q = explicit quiet reset assertion (no edge), quiet high edge, no-edge
  release, quiet first low edge. Start with a fresh env for independent histories.
  A physical Get G(slot,s) presents (4,3,s,slot,0xff,0): s is 0..31, slot
  is one of 00/08/10/18/20/28 byte offsets. A quiet probe P(slot) is an
  inactive Get image with source 0; it never creates an offer. Reports
  R(src,bits) are one reset-low edge, one named I/D/U/L2 source, 48-bit bits,
  others (valid,bits)=(0,0); leave at least one quiet report edge between reports.
* Oracle throughout: conditional-RTL2Spec, accepted design document P-LINK
  99–113, P-SELECT 115–129, P-CAUSE 131–145, P-VALUE 147–161, P-CAPTURE
  163–177, P-IRQ 179–193, P-RESET 195–209 and explicit input history.
  Calculate expected before an observation; never use a prior response,
  State/RTL implementation or a tool initial value to establish history.
* Every target E- compares reset, the physically sampled A payload against
  the intended fields (masks f/3/1f/3fffffff/ff/FULL), all A/D controls and
  both IRQ bits (1) and four valid/bits pairs (1/48-bit). Candidate A.ready
  equals driven D.ready, D.valid equals driven A.valid. Compare D head
  (1,3,s) for Get and (0,admitted_size,s) for a later admitted non-read
  (masks f/3/1f), plus D.data. FULL = 2**64-1 for known slots, including
  upper zeros; for value with unknown lanes, compare
  HIGH=0xffff000000000000 OR the byte masks for known lanes. E+ compares
  state through the same slot when selected, never another consumption.
  No-edge comparisons use COMB/NO_EDGE, same edge and half-tick, no UID.
* Use env.run, Frame/Request/Event, cycle and reset_level, not direct pin
  writes. From E- separately count actual A.accept and D.consume, each
  against the offered (epoch, accepted edge, request ordinal), not source.
  Waiting retains the offer and all A fields, but neither delivery count
  increases. Isolated readbacks are separate quiet Get E- with distinct
  UIDs and full response checks. B = at most 12 controlled rising edges
  from target per window, at most six isolated slot readbacks, two explicit
  idle edges checking no extra delivery, and finish with both ledgers
  conserved and empty outstanding, no implicit clock advance. For an
  un-released window, compare the zero-delivery endpoint while still held;
  never withdraw it or claim successful finish. Continue only as permitted
  in a matched release history; the independent terminal case needs a
  terminal/hold contract and a non-cancelling evidence path.
* Controls labelled “negative” below denote a wrong comparison or sample
  mutation at the named phase, not an illegal physical transaction. Blocked
  positive histories are specified but not driven. OPEN-BUS-01 (producer
  fields/address/hold/terminal), OPEN-POLICY-01 (register/producer/IRQ),
  OPEN-RESET-01 (reset/first access/startup), OPEN-VERIFY-01 (real checking,
  completion and signed execution as applicable) remain open. The spec's
  index 29 table gives the reverse requirement/coverage and gap mapping.
  Deferred write contracts remain in the verification specification; they
  have no collected placeholder nodes.
"""

from dataclasses import replace
from itertools import product

import pytest

from ..transactions import Event, Frame, Offer, Progress, Request, Slot


SLOTS = (Slot.CAUSE, Slot.VALUE, Slot.ENABLE, Slot.GLOBAL_MASK, Slot.ACCRUED, Slot.LOCAL_MASK)
ADDRESSES = dict(zip(SLOTS, (0x00, 0x08, 0x10, 0x18, 0x20, 0x28), strict=True))
SOURCES = ("icache", "dcache", "uncache", "l2")
WINDOWS = ("idle", "wait", "read")
SLOT_IDS = tuple(slot.name.lower().replace("_", "-") for slot in SLOTS)
NARROW_SLOTS = tuple(slot for slot in SLOTS if slot != Slot.VALUE)
FULL = 0xffff_ffff_ffff_ffff
HIGH = 0xffff_0000_0000_0000
OLD = 0x1122_3344_5566
QUIET = ((0, 0),) * 4
WINDOW_CASES = tuple(pytest.param(source, window, report, id=f"{source}-{window}-{'report' if report else 'quiet'}")
                     for source, window, report in product(SOURCES, WINDOWS, (False, True)))


def _registers(cause, value, accrued):
    return dict(zip(SLOTS, (cause, value, 0xf, 0, accrued, 0), strict=True))


def _snapshot(snap, phase, epoch, edge, uid, slot, data, *, source=0, reset=False,
              ready=False, reports=QUIET, fire=False, mask=FULL, irq=(0, 0)):
    context = f"conditional-RTL2Spec {phase} epoch={epoch} edge={edge} request={uid} slot={slot.name}"
    valid = int(uid is not None)
    assert (snap.phase.value, snap.epoch, snap.edge, snap.request, snap.reset) == (
        phase, epoch, edge, uid, int(reset)), context
    assert snap.a.payload == (4, 3, source, ADDRESSES[slot], 0xff, 0), f"{context}: A payload"
    assert (snap.a.valid, snap.a.ready) == (valid, int(ready)), f"{context}: A controls"
    assert (snap.d.valid, snap.d.ready) == (valid, int(ready)), f"{context}: D controls"
    assert (snap.d.opcode, snap.d.size, snap.d.source) == (1, 3, source), f"{context}: D header"
    assert snap.d.data & mask == data, (
        f"{context}: D.data expected={data:#018x} actual={snap.d.data:#018x} mask={mask:#018x}")
    assert snap.accept is fire, f"{context}: A acceptance"
    assert snap.consume is fire, f"{context}: D consumption"
    assert snap.uid == ((epoch, edge, uid) if fire else None), f"{context}: delivery ID"
    assert tuple((r.valid, r.bits) for r in snap.reports) == reports, f"{context}: report inputs"
    assert snap.irq_global == irq[0], f"{context}: global IRQ"
    assert snap.irq_local == irq[1], f"{context}: local IRQ"


class Scenario:
    """Apply fixed observations to one real environment and account for both deliveries."""

    def __init__(self, bench, *, prior=None):
        self.bench = bench
        start = bench.progress()
        self.ledger = Progress(0, 0, start.half_tick, False, (), (), (), ()) if prior is None else prior
        assert start == self.ledger and not self.ledger.outstanding

    async def edge(self, slot, before, *, after=None, bus="idle", source=0, event=None,
                   ready_idle=False, reset=False, known=0x3f, known_after=None, readbacks=None,
                   irq=(0, 0), irq_after=None):
        after = before if after is None else after
        known_after = known if known_after is None else known_after
        irq_after = irq if irq_after is None else irq_after
        old = self.ledger
        edge, epoch = old.edge + 1, old.epoch
        valid, ready = bus != "idle", bus == "read" or ready_idle
        request = Request(slot, source=source) if valid else None
        uid = (old.outstanding[0] if old.outstanding else len(old.offered) + 1) if valid else None
        reports = tuple((1, event[1]) if event and event[0] == name else (0, 0) for name in SOURCES)
        frame = Frame(request, ready=ready, event=Event(*event) if event else None, reset=reset, select=slot)

        # Check the target before asking for any subsequent readback. When a
        # coverage-linked readback is requested, the env's own checker first
        # compares the target and stops on its first mismatch before issuing it.
        reads = () if readbacks is None else tuple(readbacks)
        trace = await self.bench.cycle(frame, readbacks=reads)
        capture = dict(source=source, reset=reset, ready=ready, reports=reports)
        mask_pre = HIGH if slot == Slot.VALUE and not known else FULL
        mask_post = HIGH if slot == Slot.VALUE and not known_after else FULL
        _snapshot(trace.target, "E-", epoch, edge, uid, slot, before, fire=valid and ready,
                  mask=mask_pre, irq=irq, **capture)
        _snapshot(trace.after, "E+", epoch, edge, uid, slot, after, mask=mask_post, irq=irq_after, **capture)
        assert trace.target.tick < trace.after.tick
        assert (trace.value_known, trace.value_known_after) == (known, known_after)
        expected = replace(old, edge=edge, half_tick=old.half_tick + 2)
        if valid:
            expected = self._delivery(expected, uid, slot, source, ready)
        assert len(trace.readbacks) == len(reads) <= 6
        last_tick = trace.after.tick
        for index, (actual, selected) in enumerate(zip(trace.readbacks, reads, strict=True), 1):
            uid_read = len(expected.offered) + 1
            _snapshot(actual, "readback", epoch, edge + index, uid_read, selected,
                      readbacks[selected], ready=True, fire=True, irq=irq_after)
            assert actual.tick > last_tick
            last_tick = actual.tick
            expected = replace(expected, edge=edge + index, half_tick=expected.half_tick + 2)
            expected = self._delivery(expected, uid_read, selected, 0, True)
        self.ledger = expected
        assert self.bench.progress() == expected
        return trace

    @staticmethod
    def _delivery(ledger, uid, slot, source, ready):
        if not ledger.outstanding:
            offer = Offer(ledger.epoch, uid, (4, 3, source, ADDRESSES[slot], 0xff, 0))
            ledger = replace(ledger, offered=ledger.offered + (offer,), outstanding=(uid,))
        if ready:
            identity = (ledger.epoch, ledger.edge, uid)
            ledger = replace(ledger, accepted=ledger.accepted + (identity,),
                             consumed=ledger.consumed + (identity,), outstanding=())
        return ledger

    async def reset_level(self, asserted, slot, before, after, *, known):
        old = self.ledger
        epoch = old.epoch + int(asserted)
        trace = await self.bench.reset_level(asserted, select=slot)
        mask = HIGH if slot == Slot.VALUE and not known else FULL
        _snapshot(trace.target, "comb", old.epoch, old.edge, None, slot, before,
                  reset=not asserted, mask=mask)
        _snapshot(trace.after, "no-edge", epoch, old.edge, None, slot, after, reset=asserted, mask=mask)
        assert trace.target.tick < trace.after.tick and trace.readbacks == ()
        assert (trace.value_known, trace.value_known_after) == (known, known)
        self.ledger = replace(old, epoch=epoch)
        assert self.bench.progress() == self.ledger
        return trace

    async def reset(self, slot=Slot.ENABLE, *, before=0xf, after=0xf, known=0):
        asserted = await self.reset_level(True, slot, before, after, known=known)
        high = await self.edge(slot, after, reset=True, known=known)
        released = await self.reset_level(False, slot, after, after, known=known)
        first = await self.edge(slot, after, known=known)
        return asserted, high, released, first

    async def prestate(self, *, value, event_source, cause, accrued):
        await self.reset()
        await self.edge(Slot.VALUE, 0, after=value, event=(event_source, value), known=0, known_after=0x3f,
                        readbacks=_registers(cause, value, accrued))

    async def check_quiet_tail(self, *, start, first, second, known=0x3f):
        """Close an intermediate target window before starting another report."""
        before_idle = self.ledger
        assert before_idle.outstanding == ()
        for slot, expected in (first, second):
            await self.edge(slot, expected, known=known)
        assert self.bench.progress() == self.ledger == replace(
            before_idle, edge=before_idle.edge + 2, half_tick=before_idle.half_tick + 4
        ), "quiet tail must not create, accept or consume an offer"
        assert self.ledger.edge - start <= 12, (
            f"target window starting at edge {start} ended at {self.ledger.edge}"
        )

    async def finish(self, *, start, cause=0, known=0x3f):
        for _ in range(2):
            await self.edge(Slot.CAUSE, cause, known=known)
        ledger = self.ledger
        assert ledger.edge - start <= 12
        assert ledger.outstanding == ()
        assert ledger.accepted == ledger.consumed
        assert tuple((o.epoch, o.request) for o in ledger.offered) == tuple(
            (epoch, uid) for epoch, _, uid in ledger.accepted)
        expected = replace(ledger, finished=True)
        assert self.bench.finish() == expected
        assert self.bench.progress() == expected
        print(f"conditional-RTL2Spec end epoch={ledger.epoch} edge={ledger.edge} "
              f"half_tick={ledger.half_tick} A={ledger.accepted} D={ledger.consumed} outstanding=()")


@pytest.mark.scenario("S-LINK-FLOW")
async def test_link_flow_windows_and_order(bus_error_env):
    """P-LINK/P-SELECT; OPEN-BUS-01. Q, reports quiet: cause=0, enable=F.

    Positive: probe enable in 00 and 01; hold G(enable,7) in 10 and raise
    ready only for 11; next edge G(cause,7) fires with a new UID despite
    same source. Insert idle then G(enable,31); D.data respectively F,0,F
    at the three fire E-, with head (1,3,s) and no change at E+.
    Negative: use last D.data for cause, or reuse prior UID by source;
    reject at second fire E-. Compare both ledgers and use B to close
    release/restart and read-only no extra delivery. API samples are reused
    only for the checked subsets. Ordinary physical write (non-read,
    mask[0]=1), old-vs-write data, no-consume write and varying size still
    need BUS encoding/size/hold witnesses and POLICY write permissions;
    no opcode or size is implied by the field width.
    """
    async def scenario(bench):
        s = Scenario(bench)
        await s.reset()
        start = s.ledger.edge
        await s.edge(Slot.ENABLE, 0xf, known=0)
        await s.edge(Slot.ENABLE, 0xf, ready_idle=True, known=0)
        await s.edge(Slot.ENABLE, 0xf, bus="wait", source=7, known=0)
        await s.edge(Slot.ENABLE, 0xf, bus="read", source=7, known=0)
        await s.edge(Slot.CAUSE, 0, bus="read", source=7, known=0)
        await s.edge(Slot.ENABLE, 0xf, known=0)
        await s.edge(Slot.ENABLE, 0xf, bus="read", source=31, known=0)
        await s.finish(start=start, known=0)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-WAIT-HOLD")
@pytest.mark.parametrize("held_edges", (1, 3), ids=("wait-1", "wait-3"))
async def test_wait_hold_value_windows(bus_error_env, held_edges):
    """P-LINK/P-SELECT/P-VALUE; OPEN-BUS-01/POLICY-01.

    Q, then R(I,0x112233445566), quiet; hold G(value,7) unchanged for 1/3
    edges and compare stable head and FULL old value at each E-/E+; zero
    A/D deltas. Positive matched release: ready goes high on first fire,
    E- old FULL value; isolated Get confirms same value and B closes.
    Negative: early delivery or stale/different D data during hold fails E-.
    Standalone no-release endpoint needs BUS hold/terminal and VERIFY
    evidence path (finish currently rejects); ready-high is not a substitute.
    Value-write positive remains blocked on BUS legal encoding/address/
    size/mask/hold and POLICY write permission: selected byte differs from
    old; compare early-commit mutation at hold E+, release E- old, E+ and
    isolated value Get merged. Existing enable reads are not value writes.
    """
    async def scenario(bench):
        history = Scenario(bench)
        await history.prestate(value=OLD, event_source="icache", cause=0, accrued=1)
        start = history.ledger.edge
        for _ in range(held_edges):
            await history.edge(Slot.VALUE, OLD, bus="wait", source=7)
        await history.edge(Slot.VALUE, OLD, bus="read", source=7, readbacks={Slot.VALUE: OLD})
        await history.finish(start=start)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-WAIT-EVENT")
@pytest.mark.parametrize("held_edges,report", (
    pytest.param(1, False, id="wait-1-quiet"), pytest.param(1, True, id="wait-1-report"),
    pytest.param(3, False, id="wait-3-quiet"), pytest.param(3, True, id="wait-3-report"),
))
async def test_wait_event_updates_live_response(bus_error_env, held_edges, report):
    """P-LINK/P-CAPTURE/P-VALUE; OPEN-BUS-01/POLICY-01.

    Q and R(I,0x123456789abc), quiet (cause=0, enable=F). Hold G(value,11)
    stable with ready=0; compare old FULL at initial and report E-. Schedule
    R(I,0xa1b2c3d4e5f6) within 1/3-edge held histories (for 1, the old
    image is the report E-). On report E+ value is the new FULL, head and
    zero deliveries unchanged. Same-history quiet control keeps old value.
    Negative: report data at E- or cached old data at first release E-
    fails. Withdraw only report valid, release the same request, compare
    current value and settle B with cause=0/value=new/accrued=1 Gets (raw
    matrix separately). The un-released endpoint is checked while held;
    standalone termination is pending BUS/VERIFY, not reset/cancellation.
    """
    async def scenario(bench):
        history = Scenario(bench)
        initial = 0x1234_5678_9abc
        payload = 0xa1b2_c3d4_e5f6
        selected = payload if report else initial
        await history.prestate(value=initial, event_source="icache", cause=0, accrued=1)
        start = history.ledger.edge
        for _ in range(held_edges - 1):
            await history.edge(Slot.VALUE, initial, bus="wait", source=11)
        await history.edge(Slot.VALUE, initial, after=selected, bus="wait", source=11,
                           event=("icache", payload) if report else None)
        await history.edge(Slot.VALUE, selected, bus="read", source=11,
                           readbacks={Slot.CAUSE: 0, Slot.VALUE: selected, Slot.ACCRUED: 1})
        await history.finish(start=start)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-READ-SLOTS")
@pytest.mark.parametrize("slot", SLOTS, ids=SLOT_IDS)
async def test_read_slots_all_six_non_destructive(bus_error_env, slot):
    """P-SELECT/P-LINK; OPEN-BUS-01/POLICY-01.

    Q, R(D,0x102030405060), quiet, then observe quiet vector in slot order
    (1,0x102030405060,F,0,2,0), all FULL. For each slot pair P in 00/01
    with G in 10/11 (held fields stable), then isolated repeat of all six
    consuming Gets to check neither read nor probe cleared anything.
    Positive: changed slot/source follows current A, without changing the
    selected value across qualified windows. Negative: selecting accrued
    for cause or reading then clearing accrued fails E- or repeat E-.
    Per slot/history B, no probe UID and one per consuming Get. Cannot
    build independently nonzero masks or vary inactive size/opcode/mask/data
    or inactive source using current P. BUS/POLICY owe legal fields (and
    mask writes); VERIFY owes one-field inactive probes including source
    without opening physical admission. No unconfirmed variant is driven.
    """
    async def scenario(bench):
        history = Scenario(bench)
        value = 0x1020_3040_5060
        expected = _registers(1, value, 2)
        await history.prestate(value=value, event_source="dcache", cause=1, accrued=2)
        first_probe = history.ledger.edge + 1
        await history.edge(slot, expected[slot])
        await history.edge(slot, expected[slot], ready_idle=True)
        await history.edge(slot, expected[slot], bus="wait", source=31)
        await history.edge(slot, expected[slot], bus="read", source=31)
        await history.edge(slot, expected[slot], bus="read", source=7, readbacks=expected)
        await history.finish(start=first_probe, cause=1)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-CAP-SINGLE")
@pytest.mark.parametrize("source,window,report", WINDOW_CASES)
async def test_capture_each_single_source_in_three_bus_windows(bus_error_env, source, window, report):
    """P-CAPTURE/P-CAUSE/P-VALUE; OPEN-POLICY-01/BUS-01.

    Q, R(I,0x112233445566), quiet, then repeat quiet reset to clear
    accrued/cause without rewriting value. For each source independently
    replay that history: report e.g. 0x102030405060 plus source ordinal
    on a quiet P(value), held G(value,7), or consuming G(value,7) edge.
    Positive: E- FULL old value; E+ FULL report payload and then separate
    FULL Gets cause=0/1/2/3, value=payload, enable=F, both masks=0. No-report
    matched control keeps old value. Negative: ignored zero code or a
    hold preventing capture fails E+/readback; never infer from cause=0.
    Record A/D per window and distinct report edge; for hold take E+
    before first release, then isolated reads and B. An independent
    no-release termination still needs BUS/VERIFY; no event ACK exists.
    """
    async def scenario(bench):
        s = Scenario(bench)
        await s.prestate(value=OLD, event_source="icache", cause=0, accrued=1)
        await s.reset(Slot.VALUE, before=OLD, after=OLD, known=0x3f)
        setup = await s.edge(Slot.CAUSE, 0, readbacks=_registers(0, OLD, 0))
        assert setup.prior == (), "pre-reset Gets cannot witness a new epoch"
        start = s.ledger.edge
        ordinal = SOURCES.index(source)
        payload = 0x1020_3040_5060 + ordinal
        value = payload if report else OLD
        expected = _registers(ordinal if report else 0, value, 1 << ordinal if report else 0)
        target = await s.edge(Slot.VALUE, OLD, after=value, bus=window, source=0 if window == "idle" else 7,
                              event=(source, payload) if report else None,
                              readbacks=expected if window != "wait" else None)
        assert all(prior is read for prior, read in zip(target.prior, setup.readbacks, strict=True))
        if window == "wait":
            release = await s.edge(Slot.VALUE, value, bus="read", source=7, readbacks=expected)
            if report:
                assert release.prior == (), "a report edge can invalidate all cached pre-state"
        await s.finish(start=start, cause=expected[Slot.CAUSE])

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-CAP-HISTORY")
async def test_capture_history_zero_code_then_nonzero_lock(bus_error_env):
    """P-CAPTURE/P-CAUSE/P-VALUE; OPEN-POLICY-01/BUS-01.

    Q + I report P0=0x112233445566, cause=0. Spaced I reports P1/P2
    (0xa1b2c3d4e5f6/0x102030405060) each replace FULL value, keep cause
    zero; spaced D report with P3=0xc1c2c3c4c5c6 sets cause=1, followed
    by L2 P4=0x010203040506 with record held and accrued=0xb. Take E-
    old/E+ new value and isolated FULL record/acc Gets per cutoff (B).
    Quiet no-valid and locked positives retain value; negative zero-code
    treated as empty/closed fails value; L2 replacing locked record fails
    at final cutoff. All-enable-off control needs legal 0x10 write and
    readback then single report; valid=0 with distinctive nonzero bits
    needs a quiet drive/observe path not exposed by Frame. Consecutive
    valid-high with changed payload needs I producer contract plus middle
    E+; quiet-spaced reports do not close that gap.
    """
    async def scenario(bench):
        s = Scenario(bench)
        await s.prestate(value=OLD, event_source="icache", cause=0, accrued=1)
        windows = (
            ("icache", 0xa1b2_c3d4_e5f6, OLD, 0xa1b2_c3d4_e5f6, 0, 1),
            (None, None, 0xa1b2_c3d4_e5f6, 0xa1b2_c3d4_e5f6, 0, 1),
            ("icache", 0x1020_3040_5060, 0xa1b2_c3d4_e5f6, 0x1020_3040_5060, 0, 1),
            ("dcache", 0xc1c2_c3c4_c5c6, 0x1020_3040_5060, 0xc1c2_c3c4_c5c6, 1, 3),
            ("l2", 0x0102_0304_0506, 0xc1c2_c3c4_c5c6, 0xc1c2_c3c4_c5c6, 1, 0xb),
        )
        for index, (source, payload, before, after, cause, accrued) in enumerate(windows, 1):
            start = s.ledger.edge
            await s.edge(Slot.VALUE, before, after=after, event=(source, payload) if source else None,
                         readbacks={Slot.CAUSE: cause, Slot.VALUE: after, Slot.ACCRUED: accrued})
            if index < len(windows):
                await s.check_quiet_tail(start=start, first=(Slot.VALUE, after),
                                         second=(Slot.ACCRUED, accrued))
        await s.finish(start=start, cause=1)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-ACC-RAW")
@pytest.mark.parametrize("source,window,report", WINDOW_CASES)
async def test_accrued_raw_bits_repeated_and_during_bus_wait(bus_error_env, source, window, report):
    """P-IRQ/P-CAPTURE; OPEN-POLICY-01/BUS-01.

    Q, report a different non-I source (D for I/U/L2 targets, U for D)
    and quiet: nonzero cause, known value, both masks zero and target raw
    bit clear. In each bus window (P(accrued), held G(accrued,7), or
    consuming G(accrued,7)), report target once with different bits.
    Positive E- FULL accrued=prior one-hot, E+ FULL prior OR target;
    substitute spaced repeat -> unchanged; IRQ[G,L]=00 throughout. FULL
    isolated Gets check accrued and locked record, settle each report
    and fire (or zero deliveries), release held Get with current accrued,
    B. Quiet no-report match retains prior; negative using qualified
    sources rather than raw fails E+. Disabled-source (not just locked)
    control needs permitted 0x10 write and confirmed enable=0 premise
    before report; that variant remains blocked.
    """
    async def scenario(bench):
        s = Scenario(bench)
        seed_source, cause, old_accrued, accumulated = {
            "icache": ("dcache", 1, 2, 3),
            "dcache": ("uncache", 2, 4, 6),
            "uncache": ("dcache", 1, 2, 6),
            "l2": ("dcache", 1, 2, 0xa),
        }[source]
        await s.prestate(value=OLD, event_source=seed_source, cause=cause, accrued=old_accrued)
        updated = accumulated if report else old_accrued
        expected = _registers(cause, OLD, updated)
        wire_source = 0 if window == "idle" else 7
        windows = ((old_accrued, 0x1020_3040_5060), (updated, 0xa1b2_c3d4_e5f6))
        for index, (old, bits) in enumerate(windows, 1):
            start = s.ledger.edge
            await s.edge(Slot.ACCRUED, old, after=updated, bus=window, source=wire_source,
                         event=(source, bits) if report else None,
                         readbacks=expected if window != "wait" else None)
            if window == "wait":
                await s.edge(Slot.ACCRUED, updated, bus="read", source=7, readbacks=expected)
            if index < len(windows):
                await s.check_quiet_tail(start=start, first=(Slot.ACCRUED, updated),
                                         second=(Slot.VALUE, OLD))
        await s.finish(start=start, cause=cause)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-IRQ-LEVEL")
@pytest.mark.parametrize("first", ["icache", "dcache"], ids=["i-first", "d-first"])
async def test_irq_level_independent_intersections_and_no_bypass(bus_error_env, first):
    """P-IRQ/P-CAPTURE; OPEN-POLICY-01/BUS-01.

    Q, zero masks; isolated spaced I/D reports construct accrued 0,1,3
    (start fresh with D for 2). Read masks/accrued FULL, see IRQ=00 at
    E-/E+; this is an admitted masked control, not all four states.
    Need positive physical 0x18/28 mask writes and policy for independent
    overlaps; optional 0x20 write not needed for 0/1/2/3 histories. With
    masks=1/2 expect G,L=00/10/01/11 for accrued=0/1/2/3; repeat one-hot
    for all four bits, each side alone; quiet screen/unmask with record
    and accrued kept. On matched cause=0 histories vary one mask before
    same single report: have its bit initially not accrued, compare both
    IRQ before/after valid rises with zero edges (needs quiet no-edge
    event drive/observe API), then directly at E-/E+. Negative raw-valid
    bypass or merged IRQs fails at no-edge/E+ respectively. FULL old
    response on writes; isolated FULL Gets of both masks/accrued/record,
    B per window; report and IRQ levels never imply consumer ACK.
    """
    async def scenario(bench):
        s = Scenario(bench)
        await s.reset()
        await s.edge(Slot.ACCRUED, 0, known=0,
                     readbacks={Slot.GLOBAL_MASK: 0, Slot.LOCAL_MASK: 0, Slot.ACCRUED: 0})
        cause, bit, second = (0, 1, "dcache") if first == "icache" else (1, 2, "icache")
        start = s.ledger.edge
        await s.edge(Slot.ACCRUED, 0, after=bit, event=(first, OLD), known=0, known_after=0x3f,
                     readbacks=_registers(cause, OLD, bit))
        await s.check_quiet_tail(start=start, first=(Slot.ACCRUED, bit), second=(Slot.VALUE, OLD))
        start = s.ledger.edge
        result_cause, result_value = (1, 0xa1b2_c3d4_e5f6) if first == "icache" else (1, OLD)
        await s.edge(Slot.ACCRUED, bit, after=3, event=(second, 0xa1b2_c3d4_e5f6),
                     readbacks=_registers(result_cause, result_value, 3))
        await s.finish(start=start, cause=result_cause)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-RESET-DEFAULT")
@pytest.mark.parametrize("slot", NARROW_SLOTS, ids=tuple(s.name.lower().replace("_", "-") for s in NARROW_SLOTS))
async def test_reset_default_async_slots_and_quiet_high_edge(bus_error_env, slot):
    """P-RESET/P-LINK; OPEN-RESET-01/BUS-01/POLICY-01.

    Q, R(D,0x102030405060), quiet: cause=1, accrued=2. Replay per named
    selection; probe with A.valid=D.ready=0, assert reset without edge.
    Positive COMB->NO_EDGE goes cause 1->0 or accrued 2->0; enable/masks
    remain F/0/0. IRQs 00. Quiet high E-/E+ keep five FULL defaults;
    release then quiet low edge, isolated Gets of five defaults and B.
    Negative synchronous-only reset fails at NO_EDGE for cause/accrued.
    Nondefault enable and both masks, prior IRQ=11 (e.g. masks=2/2 and
    accrued=2), need producers' accepted pre-reset write fields/permissions;
    repeat so each nondefault collapses before an edge, not merely stable
    00. No-edge D.ready toggle under reset (A.valid=0 only) additionally
    needs observation API and reset precondition review; do not send a
    request or report while reset high. No UID on probes or quiet edges.
    """
    async def scenario(bench):
        history = Scenario(bench)
        value = 0x1020_3040_5060
        old = _registers(1, value, 2)
        defaults = _registers(0, value, 0)
        await history.prestate(value=value, event_source="dcache", cause=1, accrued=2)
        start = history.ledger.edge
        await history.reset(slot, before=old[slot], after=defaults[slot], known=0x3f)
        await history.edge(slot, defaults[slot], readbacks={s: defaults[s] for s in NARROW_SLOTS})
        await history.finish(start=start)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-RESET-KEEP")
async def test_reset_keep_known_value_across_three_windows(bus_error_env):
    """P-RESET/P-VALUE; OPEN-RESET-01/POLICY-01/BUS-01.

    Q + R(D,0x112233445566), quiet: all six bytes sourced by that report.
    With P(value), A.valid=D.ready=0 and all report valid low, compare
    FULL 0x0000112233445566 before/after no-edge assert, high quiet E-/E+,
    no-edge release. Positive: same value in all three windows even as
    reset clears cause/accrued; two no-edge windows each span zero rising
    edges and no window has a delivery. Negative clear-on-reset fails
    first NO_EDGE. Take quiet first low edge then G(value,7), compare
    FULL and D head, settle that UID and B; no high-period consumption or
    startup-value claim, and no need to write to pre-establish known value.
    """
    async def scenario(bench):
        history = Scenario(bench)
        await history.prestate(value=OLD, event_source="dcache", cause=1, accrued=2)
        start = history.ledger.edge
        await history.reset(Slot.VALUE, before=OLD, after=OLD, known=0x3f)
        await history.edge(Slot.VALUE, OLD, bus="read", source=7)
        await history.finish(start=start)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-RESET-UNKNOWN")
async def test_reset_unknown_value_only_compares_known_bits(bus_error_env):
    """P-RESET/P-VALUE; OPEN-RESET-01/BUS-01/POLICY-01.

    Fresh native instance, no write or report history. P(value) quiet
    across no-edge assert, high quiet E-/E+, and no-edge release. Compare
    0 with HIGH only, log all six unknown lane indexes each window,
    no delivery/UID, unchanged half-tick for each reset transition.
    Positive separate post-quiet history: one admitted I report defines
    FULL 0x0000112233445566, then isolated Get of now-known value, B.
    No pre-init Get; for negative comparison, vary unknown low bits in
    synthetic observation (must not matter); bit 48 flip must fail.
    First read/X needs reset publisher/startup software contract and
    appropriate four-state or independent observation; partial write
    provenance needs lawful size/mask/write fields. Neither gap closes
    with two-state defaults or the known-value event control.
    """
    async def scenario(bench):
        history = Scenario(bench)
        start = history.ledger.edge
        windows = await history.reset(Slot.VALUE, before=0, after=0, known=0)
        for trace in windows:
            for sample, known in ((trace.target, trace.value_known), (trace.after, trace.value_known_after)):
                unknown = tuple(lane for lane in range(6) if not (known & (1 << lane)))
                assert unknown == (0, 1, 2, 3, 4, 5)
                print(f"conditional-RTL2Spec epoch={sample.epoch} edge={sample.edge} "
                      f"phase={sample.phase.value} unknown_value_lanes={unknown}")
        await history.edge(Slot.VALUE, 0, after=OLD, event=("icache", OLD), known=0, known_after=0x3f,
                           readbacks={Slot.VALUE: OLD})
        await history.finish(start=start)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-RESET-RESUME")
@pytest.mark.parametrize("slot", SLOTS, ids=SLOT_IDS)
async def test_reset_resume_known_state_and_first_admitted_access(bus_error_env, slot):
    """P-RESET/P-LINK/P-SELECT; OPEN-RESET-01/BUS-01/POLICY-01.

    Q, R(I,0x112233445566), quiet; reset again. P(value) in no-edge
    release and quiet first physical E-/E+: FULL known value, no UID,
    IRQ=00. Replay P for desired resettable slots, expected 0/F/0/0/0.
    Positive first business G(value,31) only after first quiet edge: E-
    head (1,3,31) and FULL known value, same value E+; B with isolated
    Gets of other defaults and no replay. Negative stale selection or
    premature response UID on quiet edge fails at first offending E-.
    Existing enable sample does not cover this known value history.
    First admitted write needs producer fields/permissions plus release
    and write-eligibility contract, then old E-/new E+ and readback with
    B; real traffic on the first physical edge remains S-RESET-FIRST.
    """
    async def scenario(bench):
        history = Scenario(bench)
        await history.prestate(value=OLD, event_source="icache", cause=0, accrued=1)
        old = _registers(0, OLD, 1)
        defaults = _registers(0, OLD, 0)
        start = history.ledger.edge
        await history.reset(slot, before=old[slot], after=defaults[slot], known=0x3f)
        await history.edge(Slot.VALUE, OLD, bus="read", source=31,
                           readbacks={s: defaults[s] for s in NARROW_SLOTS})
        await history.finish(start=start)

    await bus_error_env.run(scenario)
