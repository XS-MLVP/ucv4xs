"""TXDAT comparisons and per-offer obligations for the observed local contract."""

from collections import deque
from dataclasses import asdict, dataclass, field

from suites.cache.l2.testbenches.txdat.coverage import History, Snapshot, Terminal
from .oracle import EdgePrediction, FifoState, POSITIONS, format_beat, hints, predict_edge, ready_valid
from .transactions import DrivePlan, TransactionTrace


@dataclass(slots=True)
class Obligation:
    epoch: int
    uid: str
    offered_at: str
    accepted_at: str | None = None
    sequence: int | None = None
    consumed: list[tuple[int, str]] = field(default_factory=list)
    cancelled: tuple[int, ...] = ()
    reset_at: str | None = None
    withdrawn: bool = False
    first_presented_at: str | None = None

    @property
    def pending(self):
        return tuple(pos for pos in POSITIONS if pos not in self.cancelled
                     and all(pos != seen for seen, _ in self.consumed))

    def terminal(self, key):
        return Terminal(self.epoch, self.uid, key, self.accepted_at,
                        tuple(pos for pos, _ in self.consumed), self.cancelled,
                        self.withdrawn, self.reset_at)


@dataclass(frozen=True, slots=True)
class EdgeRecord:
    tick: int
    before: Snapshot
    after: Snapshot
    plan: DrivePlan
    history: History
    a: bool  # Actual N-minus A, for reconciliation.
    f: bool  # Actual N-minus F, for reconciliation.
    previous_uid: str | None
    prediction: EdgePrediction


class TxdatChecker:
    """The direct Toffee Scoreboard compares values, while O-FIFO owns 1 A to 2 F."""

    def __init__(self, scoreboard, coverage):
        self.scoreboard = scoreboard
        self.coverage = coverage
        self.state = FifoState()
        self.emissions = {}
        self.ledger = {}
        self.offered = None
        self.outstanding = {}
        self.accepted_count = 0
        self.quiet = deque(maxlen=2)
        self.edges = []
        self.comparisons = []
        self.observations = {}
        self.links = []
        self.terminals = {}
        self._sampled_completions = set()

    @property
    def epoch(self):
        return self.state.epoch

    @property
    def history(self):
        return self.state.history

    def validate_plan(self, plan):
        """Register caller emission first, then enforce source-history rules.

        Emission is an API event and does not claim that DUT pins were sampled.
        The offered snapshot is recorded only after the driver settles.
        """
        if not isinstance(plan, DrivePlan):
            raise TypeError(f'drive plan requires DrivePlan, got {type(plan).__name__}')
        uid = plan.ingress.uid
        if plan.offer is not None:
            if self.offered is not None and self.offered != plan.ingress:
                raise ValueError(f'CK-SOURCE: outstanding offer {self.offered.uid} must stay stable')
            emission = self.emissions.get(plan.offer.uid)
            if emission is not None and emission[1] != plan.offer:
                raise ValueError(f'CK-SOURCE: reused offer UID {plan.offer.uid}')
            if (emission is not None or uid in self.ledger) and self.offered is None:
                raise ValueError(f'CK-SOURCE: reused offer UID {uid}')
            if emission is None:
                self.emissions[plan.offer.uid] = (self.epoch, plan.offer)
            return
        if not plan.reset and self.offered is not None:
            raise ValueError(f'CK-SOURCE: outstanding offer {self.offered.uid} must stay stable')

    def transaction(self, uid):
        """Resolve immutable emission and evidence for one case-local UID."""
        emission = self.emissions.get(uid)
        record = self.ledger.get(uid)
        if emission is None:
            if record is None:
                raise KeyError(uid)
            raise KeyError(f'{uid}: transaction has no emitted request')
        epoch, request = emission
        observations = self.observations
        if record is None:
            return TransactionTrace(
                epoch=epoch,
                uid=uid,
                emitted=request,
                offered=None,
                accepted=None,
                sequence=None,
                first_presentation=None,
                deliveries=(),
                terminal=None,
                reset=None,
            )
        reset = observations.get(record.reset_at) if record.reset_at is not None else None
        return TransactionTrace(
            epoch=record.epoch,
            uid=record.uid,
            emitted=request,
            offered=observations.get(record.offered_at),
            accepted=observations.get(record.accepted_at),
            sequence=record.sequence,
            first_presentation=observations.get(record.first_presented_at),
            deliveries=tuple(observations[key] for _, key in record.consumed),
            terminal=self.terminals.get(uid),
            reset=reset,
        )

    def transactions(self):
        """Return traces in first-emission order without mutating any state."""
        return tuple(self.transaction(uid) for uid in self.emissions)

    def _compare(self, key, check, expected, actual, identity=None):
        try:
            self.scoreboard.check(expected=expected, actual=actual)
        except Exception as error:
            self.comparisons.append((key, check, identity, False))
            error.add_note(f'TXDAT {key} {check} epoch={self.epoch} identity={identity!r}')
            raise
        self.comparisons.append((key, check, identity, True))

    def _remember(self, obs):
        if obs.key in self.observations:
            raise ValueError(f'duplicate TXDAT observation key {obs.key}')
        self.observations[obs.key] = obs

    def _check_drive(self, obs, plan):
        self._compare(obs.key, 'CK-SOURCE drive',
                      (plan.reset, plan.offer is not None, plan.ready, plan.ingress, plan.status),
                      (obs.reset, obs.in_valid, obs.out_ready, obs.ingress, obs.status))

    def _check_pins(self, obs, plan, history):
        self._check_drive(obs, plan)
        self._check_outputs(obs, plan, history)

    def _check_outputs(self, obs, plan, history):
        key, slot = obs.key, history.slot
        expected_hints = (False, False) if plan.reset else hints(history.q, plan.status)
        self._compare(key, 'O-RST/O-HINT hints' if plan.reset else 'O-HINT hints',
                      expected_hints, (obs.mshr_hint, obs.sinkb_hint))
        ready, valid = ready_valid(history, plan)
        self._compare(key, 'O-FIFO ready/valid', (ready, valid),
                      (obs.in_ready, obs.out_valid), slot.identity if slot else None)
        if valid:
            expected = format_beat(slot.accepted, slot.position)
            actual = asdict(obs.dat) if obs.dat is not None else None
            identity = (*slot.identity, slot.position)
            self._compare(key, 'O-FMT DAT', asdict(expected), actual, identity)
            lanes = obs.dat.data.to_bytes(32, 'little')
            even_lanes = tuple(j for j, byte in enumerate(lanes)
                               if (byte.bit_count() + ((obs.dat.dataCheck >> j) & 1)) % 2 == 0)
            self._compare(key, 'O-FMT odd parity', (), even_lanes, identity)

    def _track_offer(self, key, plan):
        if plan.offer is not None and self.offered is None:
            self.offered = plan.ingress
            uid = plan.offer.uid
            self.ledger[uid] = Obligation(self.epoch, uid, key)

    def observe(self, obs, plan):
        self._remember(obs)
        history = self.history
        self._check_pins(obs, plan, history)
        self._track_offer(obs.key, plan)
        if not plan.reset:
            self.links.extend(self.coverage.sample_comb(obs, history))

    def observe_previous(self, obs, plan):
        self._remember(obs)
        self._check_pins(obs, plan, self.history)

    def edge(self, before, after, plan, tick):
        history = self.history
        slot = history.slot
        a = not before.reset and before.in_valid and before.in_ready
        f = not before.reset and before.out_valid and before.out_ready
        self._remember(before)
        self._remember(after)
        prediction = predict_edge(self.state, plan)
        self.edges.append(EdgeRecord(tick, before, after, plan, history, a, f,
                                     slot.accepted.uid if slot else None, prediction))
        self._check_drive(before, plan)
        self._compare(before.key, 'O-FIFO actual A/F', {'A': prediction.a, 'F': prediction.f},
                      {'A': a, 'F': f}, slot.identity if slot else None)
        self._check_outputs(before, plan, history)
        self._track_offer(before.key, plan)
        if not plan.reset:
            self.links.extend(self.coverage.sample_comb(before, history))
        # The plan and reference history own the transition. Actual N-minus corroborates
        # the events and supplies the evidence keys for acceptance and delivery.
        if prediction.f:
            record = self.outstanding[slot.accepted.uid]
            record.consumed.append((slot.position, before.key))
            if slot.position == POSITIONS[1]:
                self.terminals[record.uid] = record.terminal(before.key)
                del self.outstanding[record.uid]
        if prediction.a:
            record = self.ledger[plan.offer.uid]
            self.accepted_count += 1
            record.sequence = self.accepted_count
            record.accepted_at = before.key
            self.outstanding[record.uid] = record
            self.offered = None
        self.state = prediction.after
        self._check_pins(after, plan, self.history)
        presented = self.state.slot
        if not plan.reset and presented is not None and presented.position == POSITIONS[0]:
            record = self.outstanding[presented.accepted.uid]
            if record.first_presented_at is None:
                record.first_presented_at = after.key
        self.links.extend(self.coverage.sample_edge(before, after, history))
        if (not plan.reset and plan.ready and plan.offer is None and slot is None
                and presented is None and not self.outstanding):
            self.quiet.append((before.key, after.key))
        else:
            self.quiet.clear()

    def assert_reset(self, before, asserted, plan):
        old = self.history
        self._remember(asserted)
        cleared = self.state.after_reset()
        self._check_pins(asserted, plan, cleared.history)
        self.links.extend(self.coverage.sample_async_reset(before, asserted, old))
        cancelled = list(self.outstanding.values())
        for record in cancelled:
            record.cancelled = record.pending
        if self.offered is not None:
            record = self.ledger[self.offered.uid]
            record.withdrawn = True
            cancelled.append(record)
        for record in cancelled:
            record.reset_at = asserted.key
            terminal = record.terminal(asserted.key)
            self.terminals[record.uid] = terminal
            self.links.extend(self.coverage.sample_terminal(terminal))
        self.state = cleared
        self.offered = None
        self.outstanding.clear()
        self.quiet.clear()

    def finish(self, *, min_accepted=0):
        """Assess existing evidence only. Drain and quiet service are explicit actions."""
        if self.accepted_count < min_accepted:
            raise AssertionError(f'TXDAT zero/missing acceptance: actual {self.accepted_count}, '
                                 f'required {min_accepted}')
        if self.offered is not None:
            raise AssertionError(f'TXDAT unaccepted offer {self.offered.uid}')
        if self.outstanding:
            debt = next(iter(self.outstanding.values()))
            raise AssertionError(f'TXDAT incomplete UID={debt.uid} epoch={debt.epoch} '
                                 f'A={debt.accepted_at} missing positions={debt.pending}')
        if len(self.quiet) != 2:
            raise AssertionError('TXDAT finish requires two observed quiet service edges')
        if (self.state.slot is not None or self.state.waiting
                or self.ledger.keys() != self.terminals.keys()):
            raise AssertionError('TXDAT ledger does not conserve all offered identities')
        observed_sequence = []
        for uid, record in self.ledger.items():
            terminal = self.terminals[uid]
            consumed = tuple(pos for pos, _ in record.consumed)
            if record.sequence is None:
                valid = (terminal.withdrawn and terminal.reset_at and not record.accepted_at
                         and not consumed and not record.cancelled)
            else:
                observed_sequence.append(record.sequence)
                valid = (not terminal.withdrawn and record.accepted_at and
                         consumed + record.cancelled == (0, 2) and
                         bool(record.cancelled) == bool(terminal.reset_at))
            if not valid:
                raise AssertionError(f'TXDAT inconsistent terminal for {uid}: {terminal}')
        if observed_sequence != list(range(1, self.accepted_count + 1)):
            raise AssertionError(f'TXDAT acceptance sequence mismatch: {observed_sequence}')
        for uid, terminal in self.terminals.items():
            if (terminal.epoch == self.epoch and terminal.consumed == (0, 2)
                    and uid not in self._sampled_completions):
                self.links.extend(self.coverage.sample_terminal(terminal))
                self._sampled_completions.add(uid)
        return tuple(self.terminals.values())
