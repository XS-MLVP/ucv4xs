"""Independent Q checks from the empty-history scenarios in the contract."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.mshr_ctl.transactions import ObservedCycle


class QuietChecker:
    """Compare public effects of an empty producer ledger on each real edge.

    The only expected history here is quiet setup followed by QuietCycle
    requests. The driver and actual input checks independently police that
    boundary. No active work can acquire an identity or completion obligation
    in this domain. Non-empty histories require their own model and checker.
    """

    def __init__(self):
        self._scoreboard = Scoreboard("mshr_ctl.quiet")
        self._quiet_edges = 0
        self._last_cycle = 0

    def _check(self, checkpoint, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as error:
            raise AssertionError(
                f"{checkpoint}: expected {expected!r}, observed {actual!r}"
            ) from error

    def check_window(self, actual, *, reset_only=False, perf_defined=False):
        self._check("CK-RESET active slots", (), actual.active_slots)
        for send in actual.sends:
            check = "CK-RESET" if reset_only else "CK-ARB/CK-WAIT"
            self._check(f"{check} {send.channel} valid", False, send.valid)
        if reset_only:
            return
        self._check("CK-RETRY credit queries", (), actual.credit_queries)
        self._check("CK-REFILL refill", None, actual.refill_latency)
        self._check("CK-NESTED index notification", None, actual.nested_index)
        self._check("CK-MISS miss", False, actual.miss)
        if perf_defined:
            self._check("CK-TELEMETRY perf", (0, 0, 0), actual.perf)
        else:
            self._check("CK-TELEMETRY uninitialized history mask", None, actual.perf)

    def advance(self, actual: ObservedCycle, *, reset):
        pre, post = actual.pre, actual.post
        self._check("CK-SAMPLE paired cycle", self._last_cycle + 1, pre.cycle)
        self._check("CK-SAMPLE paired cycle", pre.cycle, post.cycle)
        self._check("CK-RESET phase", (reset, reset), (pre.reset, post.reset))
        self.check_window(pre, reset_only=reset, perf_defined=self._quiet_edges >= 2)
        self.check_window(post, reset_only=reset, perf_defined=self._quiet_edges >= 1)
        self._check("CK-WAIT delivery at rising edge", (),
                    tuple(send.channel for send in actual.accepted_sends))
        self._last_cycle = pre.cycle
        self._quiet_edges = 0 if reset else self._quiet_edges + 1

    def finish(self, offered_cycles):
        self._check("CK-SAMPLE all offered cycles checked", offered_cycles, self._last_cycle)


class CleanProbeChecker:
    """Compare the fixed sample and account for both physical-slot generations."""

    def __init__(self, replay):
        self.replay = replay
        self.next_edge = 12
        self.generation = None
        self.retired = []
        self.probe_enqueued = None
        self.probe_blocked = []
        self.probe_accepted = None

    def before_response(self, edge):
        if edge == self.replay.ack_edge:
            assert self.probe_accepted is not None and self.probe_accepted < edge, (
                f"edge {edge} C withheld until the matching public B is accepted"
            )

    def compare(self, edge, actual):
        from dataclasses import fields

        from suites.cache.l2.testbenches.mshr_ctl.model import expected_clean_probe

        assert edge == self.next_edge, f"clean-probe skipped edge {self.next_edge}"
        expected = expected_clean_probe(self.replay, edge)
        for field in fields(expected):
            if field.name == "probe_send" and self.replay.stall_probe:
                continue
            got = getattr(actual, field.name)
            want = getattr(expected, field.name)
            assert got == want, (
                f"{self.replay} edge {edge} {field.name}: expected {want!r}, got {got!r}"
            )
        self._compare_probe(edge, actual)
        if actual.allocation is not None:
            assert self.generation is None and not actual.active_slots
            self.generation = (edge, actual.allocation[-1])
        if actual.active_line is not None and actual.active_line[2]:
            assert self.generation is not None and actual.active_slots == (0,)
            self.retired.append((self.generation, edge))
            self.generation = None
        self.next_edge += 1

    def _compare_probe(self, edge, actual):
        if actual.probe_enqueue is not None:
            assert self.probe_enqueued is None
            self.probe_enqueued = edge

        if actual.probe_send is None:
            assert not self.probe_blocked or self.probe_accepted is not None, (
                f"edge {edge} pending public B disappeared before acceptance"
            )
            return

        assert self.probe_enqueued is not None and self.probe_enqueued < edge, (
            f"edge {edge} public B before internal enqueue"
        )
        assert self.probe_accepted is None, f"edge {edge} duplicate public B"
        ready, opcode, param, address, data = actual.probe_send
        expected_payload = (6, 1, 0x20080000, 0)  # ProbeBlock toB for the known clean line.
        assert (opcode, param, address, data) == expected_payload, (
            f"edge {edge} public B payload does not match the clean probe"
        )
        assert bool(ready) == (edge not in self.replay.probe_wait_edges), (
            f"edge {edge} public B ready does not match the consumer permission"
        )
        if ready:
            self.probe_accepted = edge
        else:
            self.probe_blocked.append(edge)

    def finish(self):
        assert self.next_edge == self.replay.length, "clean-probe sample window incomplete"
        assert self.probe_enqueued is not None and self.probe_accepted is not None
        assert self.probe_accepted < self.replay.ack_edge
        assert bool(self.probe_blocked) == self.replay.stall_probe
        assert self.generation is None, "clean-probe generation still pending"
        assert self.retired == [
            ((1065, 64), 1081),
            ((1096, 81), self.replay.ack_edge + 19),
        ]


class CapacityChecker:
    """Compare the sample and account for each delivered or retired obligation."""

    def __init__(self, replay):
        from collections import Counter
        from suites.cache.l2.testbenches.mshr_ctl.model import CapacityLedger

        self.ledger = CapacityLedger(replay)
        self._next_edge = 12
        self._retirements = {}
        self._retired = []
        self._generations = Counter()
        self._allocated_next = None
        self._deliveries = Counter()
        self._peak = 0
        self.reservation_windows = {}
        self._last = None
        self._pending_txreq = {}
        self._accepted_txreq = {}
        self.txreq_window = {}
        self._pending_ack = {}
        self._accepted_ack = {}
        self._completed_data = set()
        self._accepted_grants = {}
        self.txrsp_window = {}
        self._last_credit_queries = ()
        self._retry_accepted_at = {}
        self.retry_competition = {}
        self.mainpipe_window = {}

    def _compare_txreq(self, edge, actual):
        offered_read = self.ledger.offers.get(edge)
        if offered_read is not None:
            assert offered_read.slot not in self._pending_txreq
            self._pending_txreq[offered_read.slot] = offered_read

        candidate_slots, internal_accepts = actual.txreq_inputs
        for read, (_, grant, _) in self.ledger.retries.items():
            if (edge > grant and read not in self._retry_accepted_at
                    and (self.ledger.competing_read is not None or read.slot in candidate_slots)):
                self._pending_txreq.setdefault(read.slot, read)
            if self.ledger.replay.dual_read_retry and edge > grant + 2:
                assert read in self._retry_accepted_at, (
                    f"capacity edge {edge} reissue deadline for {read}"
                )
        candidates = tuple(sorted(self._pending_txreq))
        assert candidate_slots == candidates, (
            f"capacity edge {edge} TXREQ candidates: expected {candidates}, got {candidate_slots}"
        )
        ready = edge not in self.ledger.wait_edges
        request = actual.txreq
        assert (request is not None) == bool(candidates), (
            f"capacity edge {edge} TXREQ valid does not match live obligations {candidates}"
        )
        accepted = ()
        if request is not None:
            sampled_ready, slot, *_ = request
            assert bool(sampled_ready) == ready, f"capacity edge {edge} TXREQ ready"
            assert slot in self._pending_txreq, f"capacity edge {edge} TXREQ member {slot}"
            read = self._pending_txreq[slot]
            expected_payload = read.txreq_payload()
            if self.ledger.replay.read_retry:
                target, credit, size = actual.request_credit
                is_retry = read in self.ledger.retries and read in self._accepted_txreq
                if is_retry:
                    _, _, kind = self.ledger.retries[read]
                    assert (target, credit) == (self.ledger.retry_home, kind), (
                        f"capacity edge {edge} retry target or credit mismatch"
                    )
                    expected_payload = (*expected_payload[:3], 0, expected_payload[4])
                else:
                    assert credit == 0, f"capacity edge {edge} original request has nonzero PCrdType"
                assert size == 6, f"capacity edge {edge} not a 64-byte read"
            assert request[1:] == expected_payload, (
                f"capacity edge {edge} TXREQ payload for {read}: "
                f"expected {expected_payload!r}, got {request[1:]!r}"
            )
            if ready:
                accepted = (slot,)

        assert internal_accepts == accepted, (
            f"capacity edge {edge} TXREQ internal accepts {internal_accepts}, public {accepted}"
        )
        for slot in accepted:
            read = self._pending_txreq.pop(slot)
            if read in self.ledger.retries and read in self._accepted_txreq:
                _, grant, _ = self.ledger.retries[read]
                assert grant < edge and read not in self._retry_accepted_at
                self._retry_accepted_at[read] = edge
            else:
                assert read not in self._accepted_txreq
                self._accepted_txreq[read] = edge

        grant = self.ledger.retry_grant_edge
        if self.ledger.competing_read and grant < edge <= grant + 2:
            self.retry_competition[edge] = (candidate_slots, internal_accepts)
        wait = self.ledger.wait_edges
        if wait.start <= edge <= wait.stop + 1:
            self.txreq_window[edge] = (candidate_slots, ready, internal_accepts)
            if edge == wait.stop + 1:
                assert not self._pending_txreq, (
                    f"capacity edge {edge} undrained TXREQ obligations {self._pending_txreq}"
                )

    def before_response(self, edge):
        """Release scripted peer feedback only after the relevant true acceptance."""
        if self.ledger.replay.track_read_feedback:
            read = self.ledger.last_beats.get(edge - 4)
            if read is not None and read not in self.ledger.paired_grant_reads:
                assert read in self._accepted_grants, (
                    f"capacity edge {edge} replacement feedback withheld before GrantData for {read}"
                )
        delayed = self.ledger.delayed_grant_read
        if delayed is not None and delayed.first_data + 6 <= edge <= delayed.first_data + 8:
            assert delayed in self._accepted_grants, (
                f"capacity edge {edge} MainPipe feedback withheld before GrantData task acceptance"
            )
        for retry, (ack, grant, kind) in self.ledger.retries.items():
            if edge == ack:
                assert retry in self._accepted_txreq and self._accepted_txreq[retry] < edge, (
                    "RetryAck withheld until original TXREQ acceptance"
                )
            if edge == grant:
                matches = tuple(query for query in self._last_credit_queries
                                if query[1:] == (self.ledger.retry_home, kind))
                assert matches == ((retry.slot, self.ledger.retry_home, kind),), (
                    "local PCrdGrant withheld without unique matching live query"
                )
        read = self.ledger.responses.get(edge)
        if read is not None:
            accepted_txreq = self._retry_accepted_at if read in self.ledger.retries else self._accepted_txreq
            accepted = accepted_txreq.get(read)
            assert accepted is not None and accepted < edge, (
                f"capacity edge {edge} CompData withheld: no earlier TXREQ accept for {read}"
            )

    def _compare_retry_credit(self, edge, actual):
        query = tuple((read.slot, self.ledger.retry_home, kind)
                      for read, (ack, grant, kind) in self.ledger.retries.items() if ack < edge <= grant)
        grant = tuple(read.slot for read, (_, grant, _) in self.ledger.retries.items() if edge == grant)
        assert actual.credit_queries == query, f"capacity edge {edge} credit query identity"
        assert actual.credit_grants == grant, f"capacity edge {edge} local grant identity/count"
        self._last_credit_queries = actual.credit_queries

    def _compare_ack(self, edge, actual):
        if (read := self.ledger.first_beats.get(edge - 1)) is not None:
            assert read in self._accepted_txreq and read.slot not in self._pending_ack
            self._pending_ack[read.slot] = read

        candidates, internal_accepts = actual.txrsp_inputs
        assert candidates == tuple(sorted(self._pending_ack)), (
            f"capacity edge {edge} TXRSP candidates {candidates}, pending {self._pending_ack}"
        )
        ready = edge not in self.ledger.ack_wait_edges
        offered = actual.txrsp
        assert (offered is not None) == bool(candidates), f"capacity edge {edge} TXRSP valid"
        accepted = ()
        if offered is not None:
            matches = [
                read for read in self._pending_ack.values()
                if offered == (int(ready), 2, self.ledger.dbid(read), 2)
            ]
            assert len(matches) == 1 and actual.txrsp_trace == 0, (
                f"capacity edge {edge} TXRSP identity/ready {offered}, pending {self._pending_ack}"
            )
            read, = matches
            if ready:
                accepted = (read.slot,)
        assert internal_accepts == accepted, (
            f"capacity edge {edge} TXRSP internal accepts {internal_accepts}, public {accepted}"
        )
        for slot in accepted:
            read = self._pending_ack.pop(slot)
            assert read not in self._accepted_ack
            self._accepted_ack[read] = edge
        wait = self.ledger.ack_wait_edges
        if wait and wait.start - 1 <= edge <= wait.stop + 2:
            self.txrsp_window[edge] = (candidates, ready, accepted)

    def _compare_read_completion(self, edge, actual):
        read = self.ledger.last_beats.get(edge)
        latency = edge - read.issue - 2 if read is not None else None
        assert actual.refill_latency == latency, (
            f"capacity edge {edge} refill latency: expected {latency}, got {actual.refill_latency}"
        )
        for slot in actual.slots:
            if slot.channel != 1 or not slot.will_free:
                continue
            read = self.ledger.reads[slot.set_index]
            assert (
                read in self._accepted_ack and self._accepted_ack[read] < edge
                and read in self._completed_data and read in self._accepted_grants
            ), f"capacity edge {edge} premature release of {read}"

    def _compare_paired_mainpipe(self, edge, actual):
        pending = {
            read.slot: read for read in self.ledger.paired_grant_reads
            if read in self._completed_data and read not in self._accepted_grants
        }
        candidates, internal_accepts = actual.mainpipe_inputs
        assert candidates == tuple(sorted(pending)), (
            f"capacity edge {edge} MainPipe candidates {candidates}, pending {pending}"
        )
        assert bool(actual.pipe_task) == bool(pending), f"capacity edge {edge} MainPipe valid"
        ready = edge in self.ledger.mainpipe_accepts
        accepted = ()
        if actual.pipe_task is not None:
            slot = actual.pipe_task[1]
            assert slot in pending, f"capacity edge {edge} MainPipe member {slot}"
            assert (actual.pipe_task, actual.grant_status) == self.ledger.grant_task(
                pending[slot], ready=ready
            ), f"capacity edge {edge} MainPipe GrantData identity or handshake"
            if ready:
                accepted = (slot,)
        self.mainpipe_window[edge] = (candidates, ready, internal_accepts)
        assert internal_accepts == accepted, f"capacity edge {edge} MainPipe internal accepts"

    def grant_read_accepted_at(self, edge):
        return next((read for read, when in self._accepted_grants.items() if when == edge), None)

    def _record_grant_task(self, edge, actual):
        if actual.pipe_task is None or actual.grant_status is None:
            return
        ready, slot, set_index, *_ = actual.pipe_task
        read = self.ledger.reads[set_index]
        assert slot == read.slot and read in self._completed_data, (
            f"capacity edge {edge} grant before last DAT or mismatched identity"
        )
        if read == self.ledger.delayed_grant_read:
            self.mainpipe_window[edge] = (read.slot, read.generation, bool(ready))
        if ready:
            assert read not in self._accepted_grants, f"capacity edge {edge} duplicate grant"
            self._accepted_grants[read] = edge

    def compare(self, edge, actual):
        from dataclasses import fields

        assert edge == self._next_edge, f"capacity sample gap at edge {edge}"
        expected = self.ledger.expected(edge, self._accepted_grants)
        replay = self.ledger.replay
        checked_separately = set()
        if self.ledger.paired_grant_reads:
            if self.ledger.mainpipe_start <= edge <= self.ledger.mainpipe_accepts[-1]:
                self._compare_paired_mainpipe(edge, actual)
                checked_separately.update(("pipe_task", "grant_status"))
            checked_separately.add("mainpipe_inputs")
        if replay.read_retry:
            self._compare_retry_credit(edge, actual)
            checked_separately.update(("credit_queries", "credit_grants", "request_credit"))
        if replay.track_txreq:
            assert actual.txreq_inputs is not None, f"capacity edge {edge} missing TXREQ inputs"
            self._compare_txreq(edge, actual)
            checked_separately.update(("txreq", "txreq_inputs"))
        if replay.track_compack:
            assert actual.txrsp_inputs is not None, f"capacity edge {edge} missing TXRSP inputs"
            self._compare_ack(edge, actual)
            self._compare_read_completion(edge, actual)
            checked_separately.update(("txrsp", "txrsp_inputs", "txrsp_trace", "refill_latency"))
        for field in fields(expected):
            if field.name in checked_separately:
                continue
            value = getattr(expected, field.name)
            if field.name == "next_slot" and value is None:
                continue  # Candidate value outside the last-slot allocation is observational.
            observed = getattr(actual, field.name)
            assert observed == value, (
                f"capacity edge {edge} {field.name}: expected {value!r}, got {observed!r}"
            )
        if replay.track_compack:
            if (read := self.ledger.last_beats.get(edge)) is not None:
                self._completed_data.add(read)
            self._record_grant_task(edge, actual)
        valid_slots = {slot.slot: slot for slot in actual.slots}
        if self._allocated_next is not None:
            destination, identity = self._allocated_next
            slot = valid_slots.get(destination)
            assert slot and (slot.channel, slot.set_index, slot.tag) == identity, (
                f"capacity edge {edge} did not allocate {identity} in slot {destination}"
            )
        self._allocated_next = None
        if actual.allocation is not None:
            destination = actual.next_slot
            assert destination in range(16) and destination not in valid_slots, (
                f"capacity edge {edge} allocation requires an empty slot, got {destination}"
            )
            set_index, tag, _, _, channel, _, _ = actual.allocation
            self._generations[destination] += 1
            self._allocated_next = (destination, (channel, set_index, tag))
        for slot, identity in self._retirements.items():
            assert slot not in valid_slots, f"capacity edge {edge} failed to retire {identity}"
            self._retired.append(identity)
        self._retirements = {
            slot.slot: (slot.slot, self._generations[slot.slot], slot.channel, slot.set_index, slot.tag)
            for slot in actual.slots if slot.will_free
        }
        if actual.txrsp is not None and actual.txrsp[0]:
            self._deliveries["txrsp"] += 1
        if actual.pipe_task is not None and actual.pipe_task[0]:
            self._deliveries["pipe_task"] += 1
        for name in ("probe_enqueue", "probe_send",
                     "probe_ack", "data_response", "allocation", "snoop_response"):
            if getattr(actual, name) is not None:
                self._deliveries[name] += 1
        if actual.txreq is not None and actual.txreq[0]:
            self._deliveries["txreq"] += 1
        self._peak = max(self._peak, len(actual.slots))
        if edge in (1155, 1156, 1184, 1185, 1186, 1187, 1204, 1205, 1206):
            self.reservation_windows[edge] = (
                len(actual.slots), actual.pipeline, actual.block, actual.next_slot,
            )
        self._last = actual
        self._next_edge += 1

    def finish(self):
        assert self._next_edge == self.ledger.replay.length, "incomplete capacity replay"
        assert not self._last.slots and not self._retirements, "unretired capacity obligations"
        reads = self.ledger.reads
        snoop = self.ledger.replay.concurrent_reads
        assert self._peak == snoop + 1
        first, *concurrent = [
            (read.slot, read.generation, 1, read.set_index, 0x2008) for read in reads
        ]
        if self.ledger.paired_grant_reads:
            paired = sorted(self.ledger.paired_grant_reads, key=self._accepted_grants.__getitem__)
            start = reads[1:].index(self.ledger.paired_grant_reads[0])
            concurrent[start:start + len(paired)] = [
                (read.slot, read.generation, 1, read.set_index, 0x2008) for read in paired
            ]
        assert self._retired == [first, (snoop, 1, 2, 0, 0x2008), *concurrent], self._retired
        count = len(reads)
        replay = self.ledger.replay
        if replay.track_txreq:
            assert not self._pending_txreq and set(self._accepted_txreq) == set(reads)
        if replay.read_retry:
            assert self._retry_accepted_at.keys() == self.ledger.retries.keys()
            assert not self._last_credit_queries
            for read, (ack, grant, kind) in self.ledger.retries.items():
                print(f"Read retry {read}: original TXREQ {self._accepted_txreq[read]}, "
                      f"RetryAck {ack}, matched local grant {grant} (type {kind}), "
                      f"reissued TXREQ {self._retry_accepted_at[read]}")
        if replay.txreq_wait:
            print(f"TXREQ wait windows (candidate slots, ready, internal accepts): {self.txreq_window}")
        if self.ledger.competing_read:
            print(f"Retry/new-read candidates and accepts: {self.retry_competition}")
        if replay.mainpipe_wait or replay.mainpipe_low_pair is not None:
            print(f"MainPipe GrantData wait and acceptance: {self.mainpipe_window}")
        if replay.track_compack:
            assert not self._pending_ack and set(self._accepted_ack) == set(reads)
            assert self._completed_data == self._accepted_grants.keys() == set(reads)
            if replay.txrsp_wait:
                print(f"TXRSP wait (candidate slots, ready, internal accepts): {self.txrsp_window}")
            ack_edges = {(read.slot, read.generation): edge for read, edge in self._accepted_ack.items()}
            print(f"CompAck accept edges by (slot, generation): {ack_edges}")
        if replay.slot0_dbids is not None:
            for read in reads[:2]:
                print(f"Slot {read.slot} generation {read.generation} address {read.address:#x}, "
                      f"Home 2 DBID {self.ledger.dbid(read):#x}: "
                      f"TXREQ {self._accepted_txreq[read]}, CompAck {self._accepted_ack[read]}, "
                      f"GrantData {self._accepted_grants[read]}")
        assert self._deliveries == {
            "allocation": count + 1, "txreq": count + len(self.ledger.retries),
            "data_response": count * 2,
            "txrsp": count, "pipe_task": count + 1,
            "probe_enqueue": 1, "probe_send": 1, "probe_ack": 1, "snoop_response": 1,
        }, self._deliveries
        print(f"Closed capacity obligations: {dict(self._deliveries)}; "
              f"retired generations: {self._retired}")


class SourceBBurstChecker:
    """Require accepted B before C, and close each snoop and read by identity."""

    def __init__(self, replay, *, ledger=None):
        from suites.cache.l2.testbenches.mshr_ctl.model import SourceBBurstLedger

        self.ledger = SourceBBurstLedger(replay) if ledger is None else ledger
        self.next_edge = 12
        self.live = {}
        self.enqueued = {}
        self.probed = {}
        self.blocked = {}
        self.full_edges = []
        self.c_done = set()
        self.replied = {}
        self.mixed_waits = {}
        self.mixed_accepts = {}
        self.mixed_overlap = []
        self.txreq = {}
        self.data_done = set()
        self.comp_ack = set()
        self.read_task = set()
        self.retired = set()
        self.lines_by_set = {line.set_index: line for line in self.ledger.lines}

    @staticmethod
    def _check(edge, label, got, want):
        assert got == want, f"burst edge {edge} {label}: expected {want!r}, got {got!r}"

    def before_response(self, edge):
        if edge in self.ledger.c_beats:
            line, _ = self.ledger.c_beats[edge]
            assert self.probed.get(line, edge) < edge, f"burst edge {edge} C before matching B"
        if edge in self.ledger.read_data:
            line, kind, _, _ = self.ledger.read_data[edge]
            assert self.txreq.get((line, kind), edge) < edge, (
                f"burst edge {edge} CompData before matching TXREQ"
            )

    def compare(self, edge, sample):
        actual = sample.channels
        self._check(edge, "sample continuity", edge, self.next_edge)
        self._check(edge, "live slot identities", {s.slot for s in actual.slots}, set(self.live))
        for slot in actual.slots:
            line, kind = self.live[slot.slot]
            self._check(edge, "live slot address", (slot.set_index, slot.tag, slot.channel),
                        (line.set_index, line.tag, 2 if kind == "snoop" else 1))

        self._probe(edge, sample)
        self._responses(edge, actual)
        self._read_outputs(edge, sample)
        self._check_mixed_mainpipe(edge, sample)
        self._snoop_response(edge, sample)

        for slot in actual.slots:
            if slot.will_free:
                owner = self.live[slot.slot]
                line, kind = owner
                complete = line in self.replied if kind == "snoop" else (
                    owner in self.read_task and owner in self.comp_ack
                )
                assert complete, f"burst edge {edge} release before completion: {owner}"
                self.retired.add(owner)
                del self.live[slot.slot]
        self._allocation(edge, sample)
        self.next_edge += 1

    def _allocation(self, edge, sample):
        actual = sample.channels
        expected = self.ledger.allocations.get(edge)
        self._check(edge, "S3 valid", actual.allocation is not None, expected is not None)
        if expected is None:
            return
        line, kind = expected
        param, home, hit, state, clients = sample.allocation_details
        if kind == "snoop":
            want = (line.set_index, line.tag, 0, 0, 2, 7, line.snoop_id)
            self._check(edge, "snoop producer", (home, hit, state, clients), (2, 1, 2, 1))
        else:
            acquire = kind == "acquire"
            want = (line.set_index, line.tag, 6 if acquire else 4, 64 if acquire else 144, 1)
            self._check(edge, "read producer", (param, hit), (int(acquire), 0))
        self._check(edge, "S3 identity", actual.allocation[:len(want)], want)
        assert actual.next_slot not in self.live, f"burst edge {edge} allocates a live slot"
        self.live[actual.next_slot] = expected

    def _probe(self, edge, sample):
        actual = sample.channels
        ready = not self.ledger.waiting_at(edge)
        self._check(edge, "B permission", sample.b_ready, ready)
        pending = {line for line, when in self.enqueued.items()
                   if when < edge and line not in self.probed}
        full = len(pending) == len(self.ledger.lines)
        if self.ledger.replay.hold_four:
            self._check(edge, "SourceB enqueue ready", sample.enqueue_ready, not full)
            if edge == self.ledger.replay.drain_window.stop:
                self._check(edge, "B obligations after drain", pending, set())
        self._check(edge, "B offers for queued obligations", actual.probe_send is not None, bool(pending))
        if actual.probe_send is not None:
            sampled_ready, opcode, param, address = actual.probe_send
            payload = opcode, param, address, actual.probe_data
            line = next((item for item in pending if item.b_payload == payload), None)
            assert line is not None, f"burst edge {edge} B payload has no queued identity: {payload}"
            self._check(edge, "B sampled readiness", bool(sampled_ready), ready)
            if sampled_ready:
                self.probed[line] = edge
            else:
                self.blocked.setdefault(line, []).append(edge)

        if actual.probe_enqueue is not None:
            set_index, tag, opcode, param = actual.probe_enqueue
            line = self.lines_by_set.get(set_index)
            assert (line, "snoop") in self.live.values() and line not in self.enqueued, (
                f"burst edge {edge} SourceB enqueue has no new live snoop: {actual.probe_enqueue}"
            )
            self._check(edge, "SourceB enqueue payload", (tag, opcode, param), (line.tag, 6, 2))
            self.enqueued[line] = edge
        if self.ledger.replay.hold_four and full:
            self.full_edges.append(edge)

    def _responses(self, edge, actual):
        c = self.ledger.c_beats.get(edge)
        self._check(edge, "C valid", actual.probe_ack is not None, c is not None)
        if c is not None:
            line, fields = c
            assert self.probed.get(line, edge) < edge and line not in self.c_done, (
                f"burst edge {edge} C before matching B or after final C"
            )
            self._check(edge, "C address/opcode/param/last", actual.probe_ack,
                        (line.set_index, line.tag, *fields))
            self._check(edge, "C error fields", actual.probe_ack_errors, (0, 0))
            if fields[-1]:
                self.c_done.add(line)

        data = self.ledger.read_data.get(edge)
        self._check(edge, "CompData valid", actual.data_response is not None, data is not None)
        if data is not None:
            line, kind, dbid, last = data
            owner = line, kind
            slot = next((slot for slot, entry in self.live.items() if entry == owner), None)
            assert slot is not None and self.txreq.get(owner, edge) < edge, (
                f"burst edge {edge} CompData without an accepted read"
            )
            self._check(edge, "CompData fields", actual.data_response, (slot, last, 4, 2, dbid, 2))
            self._check(edge, "CompData errors", actual.data_status[:2], (0, 0))
            if last:
                self.data_done.add(owner)
        self._check(edge, "unexpected RXRSP", actual.completion_response, None)

    def _read_outputs(self, edge, sample):
        actual = sample.channels
        if actual.txreq:
            ready, slot, opcode, address, allow_retry, expect_ack = actual.txreq
            owner = self.live.get(slot)
            assert owner is not None and owner[1] in ("acquire", "get") and owner not in self.txreq, (
                f"burst edge {edge} TXREQ does not match an outstanding read: {actual.txreq}"
            )
            line, kind = owner
            self._check(edge, "TXREQ address/flags", (address, allow_retry, expect_ack),
                        (line.address >> 2, 1, 1))
            if kind == "acquire":
                self._check(edge, "ReadUnique opcode", opcode, 7)
            else:
                # CHI E.b coherent read encodings. The parent Get ledger
                # requires a coherent read after invalidation.
                assert opcode in (1, 2, 3, 7, 0x26), f"burst edge {edge} Get TXREQ is not a read"
            if ready:
                self.txreq[owner] = edge

        if actual.txrsp:
            ready, home, dbid, opcode = actual.txrsp
            pending = {peer_id: (line, kind) for line, kind, peer_id, _ in self.ledger.read_data.values()
                       if (line, kind) in self.data_done and (line, kind) not in self.comp_ack}
            assert dbid in pending, f"burst edge {edge} CompAck has no completed read: {dbid}"
            self._check(edge, "CompAck home/opcode", (home, opcode), (2, 2))
            if ready:
                self.comp_ack.add(pending[dbid])

        if actual.pipe_task and actual.snoop_response is None:
            ready, slot, set_index, tag, opcode, source, cmo, _ = actual.pipe_task
            owner = self.live.get(slot)
            assert owner in self.data_done and owner not in self.read_task, (
                f"burst edge {edge} TL task without a unique completed read: {actual.pipe_task}"
            )
            line, kind = owner
            acquire = kind == "acquire"
            self._check(edge, "TL task identity", (set_index, tag, opcode, source, cmo),
                        (line.set_index, line.tag, 5 if acquire else 1, self._read_source(line, kind), 0))
            channel, _, denied, corrupt = sample.response_status
            self._check(edge, "TL task channel/errors", (channel, denied, corrupt), (1, 0, 0))
            if ready:
                self.read_task.add(owner)

    @staticmethod
    def _read_source(line, kind):
        return 64 if kind == "acquire" else 144

    def _check_mixed_mainpipe(self, edge, sample):
        window = self.ledger.replay.mixed_window
        if window is None:
            return
        if edge == window.release_deadline:
            assert all((line, "snoop") in self.retired for line in self.ledger.mixed_pair), (
                f"burst edge {edge} mixed snoops did not retire before the next activity"
            )
        if not window.start <= edge < window.release_deadline:
            return

        actual = sample.channels
        ready = window.consumer_ready(edge)
        self._check(edge, "MainPipe consumer permission", sample.mainpipe_ready, ready)
        self._check(edge, "MainPipe S2/S3 status",
                    actual.pipeline, (edge - 2 in self.mixed_accepts, False))
        self._check(edge, "unexpected separate TXRSP in snoop window", actual.txrsp, None)
        candidates, accepts = actual.mainpipe_inputs
        pending = {
            slot: line for slot, (line, kind) in self.live.items()
            if kind == "snoop" and line in self.ledger.mixed_pair
            and line in self.c_done and line not in self.replied
        }
        assert set(candidates) <= pending.keys(), (
            f"burst edge {edge} ineligible MainPipe candidate: {candidates}"
        )
        self._check(edge, "MainPipe offer for a candidate",
                    actual.pipe_task is not None, bool(candidates))
        if actual.pipe_task is not None:
            task_ready, slot, *_ = actual.pipe_task
            self._check(edge, "MainPipe task ready", bool(task_ready), ready)
            assert slot in candidates and actual.snoop_response is not None, (
                f"burst edge {edge} MainPipe offer has no eligible snoop identity"
            )
            self._check(edge, "MainPipe internal accepts", accepts, (slot,) if ready else ())
            if ready:
                self.mixed_accepts[edge] = pending[slot]
            else:
                for candidate in candidates:
                    self.mixed_waits.setdefault(pending[candidate], []).append(edge)
        else:
            self._check(edge, "MainPipe internal accepts", accepts, ())
        if len(candidates) > 1:
            self.mixed_overlap.append(edge)
        self._check(edge, "MainPipe bounded acceptance", edge in self.mixed_accepts,
                    edge in window.accepts)

    def _snoop_response(self, edge, sample):
        actual = sample.channels
        if actual.snoop_response is None:
            return
        ready, slot, set_index, tag, *_ = actual.pipe_task
        line = self.lines_by_set.get(set_index)
        assert (self.live.get(slot) == (line, "snoop") and line in self.c_done
                and line not in self.replied), (
            f"burst edge {edge} snoop reply before final C or without unique ownership"
        )
        self._check(edge, "snoop task tag", tag, line.tag)
        target, txn_id, _, opcode, resp = actual.snoop_response
        self._check(edge, "snoop reply route/identity/resp",
                    (sample.snoop_route, target, txn_id, opcode, resp), line.snoop_reply)
        if ready:
            self.replied[line] = edge

    def finish(self):
        owners = set(self.ledger.allocations.values())
        lines = set(self.ledger.lines)
        reads = {(line, kind) for line, kind in owners if kind != "snoop"}
        assert self.next_edge == self.ledger.replay.length and not self.live
        assert self.retired == owners, self.retired
        assert set(self.enqueued) == set(self.probed) == self.c_done == set(self.replied) == lines
        assert set(self.txreq) == self.data_done == self.comp_ack == self.read_task == reads
        want_wait = {line: count for line, count in zip(self.ledger.lines, (0, 0, 39, 17)) if count}
        got_wait = {line: len(edges) for line, edges in self.blocked.items()}
        replay = self.ledger.replay
        if replay.mixed_window is not None:
            pair = set(self.ledger.mixed_pair)
            assert set(self.mixed_accepts.values()) == set(self.mixed_waits) == pair
            assert {line: edge for edge, line in self.mixed_accepts.items()} == {
                line: self.replied[line] for line in pair
            }
        if replay.hold_four:
            assert self.full_edges and replay.full_hold.stop - 1 in self.full_edges
            assert set(self.probed.values()) == set(replay.drain_window), self.probed
            assert all(self.enqueued[line] in replay.full_hold for line in lines), self.enqueued
        else:
            assert got_wait == (want_wait if replay.delay else {}), got_wait


class PendingProbeChecker(SourceBBurstChecker):
    """Track full queue and each unqueued snoop derived from legal allocations."""

    def __init__(self, replay, ledger):
        super().__init__(replay, ledger=ledger)
        self.reads = {(read, "acquire") for read in ledger.fills.reads}
        self.snoop_allocations = {}
        self.peak_depth = 0
        self.peak_half = 0
        self.pending_windows = {}
        self.c_edges = {}

    @staticmethod
    def _read_source(line, kind):
        return line.source

    def before_response(self, edge):
        if edge in self.ledger.read_data:
            line, kind, _, _ = self.ledger.read_data[edge]
            assert self.txreq.get((line, kind), edge) < edge, (
                f"pending probes edge {edge}: CompData before matching TXREQ"
            )

    def _allocation(self, edge, sample):
        actual = sample.channels
        read = self.ledger.read_allocations.get(edge)
        for probe in self.ledger.lines:
            if edge == probe.arrival + 6:
                assert probe in self.snoop_allocations, f"snoop {probe.snoop_id:#x} missed allocation"
        if read is not None:
            self._check(edge, "read allocation", actual.allocation,
                        (read.set_index, read.tag, 6, read.source, 1, 0, 0))
            self._check(edge, "read NtoT miss", sample.allocation_details[:3], (1, 0, 0))
            owner = read, "acquire"
        elif actual.allocation is not None:
            line = self.lines_by_set.get(actual.allocation[0])
            assert line is not None and line not in self.snoop_allocations, (
                f"edge {edge} missing or duplicate snoop owner: {actual.allocation}"
            )
            assert edge in (line.arrival + 4, line.arrival + 5), (edge, line)
            assert (line.fill, "acquire") in self.retired, (edge, "snoop before read retired", line)
            self._check(edge, "SnpUnique S3 address and ID", actual.allocation,
                        (line.set_index, line.tag, 0, 0, 2, 7, line.snoop_id))
            self._check(edge, "SnpUnique permission", sample.allocation_details, (0, line.home, 1, 2, 1))
            self.snoop_allocations[line] = edge
            owner = line, "snoop"
        else:
            return

        assert actual.next_slot not in self.live, (edge, "allocation overwrites live owner")
        self.live[actual.next_slot] = owner

    def _probe(self, edge, sample):
        actual = sample.channels
        ready = not (self.ledger.replay.held and 1366 <= edge < 1408)
        self._check(edge, "B permission", sample.b_ready, ready)
        queued = self.enqueued.keys() - self.probed.keys()
        self._check(edge, "probe queue depth", sample.queue_depth, len(queued))
        self._check(edge, "probe queue ready", sample.enqueue_ready, len(queued) < 4)
        self.peak_depth = max(self.peak_depth, len(queued))

        # The committed clean grant creates one entry obligation per live
        # SnpUnique. Enqueue acceptance removes only that owner's obligation.
        pending = {slot: line for slot, (line, kind) in self.live.items()
                   if kind == "snoop" and line not in self.enqueued}
        candidates, accepted = sample.enqueue_contenders
        assert len(candidates) == len(set(candidates)), (edge, "duplicate SourceB candidate")
        self._check(edge, "pending SourceB obligations", set(candidates), set(pending))
        self._check(edge, "SourceB acceptance count", len(accepted), int(bool(pending) and len(queued) < 4))
        self.peak_half = max(self.peak_half, *(sum(slot // 8 == half for slot in pending)
                                              for half in (0, 1)))
        if pending and len(queued) == 4:
            self.full_edges.append(edge)
        if edge >= 1393 and (pending or queued):
            self.pending_windows[edge] = (len(queued), tuple(sorted(pending)), accepted)

        self._check(edge, "B offer for queued obligations", actual.probe_send is not None, bool(queued))
        if queued:
            sampled_ready, opcode, param, address = actual.probe_send
            line = next((line for line in queued if line.b_payload == (opcode, param, address, actual.probe_data)),
                        None)
            assert line is not None, (edge, "B payload outside queued obligations", actual.probe_send)
            self._check(edge, "B sampled readiness", bool(sampled_ready), ready)
            if ready:
                self.probed[line] = edge
            else:
                self.blocked.setdefault(line, []).append(edge)

        if accepted:
            slot, = accepted
            assert slot in pending, (edge, "duplicate or ineligible SourceB acceptance", slot)
            line = pending[slot]
            self._check(edge, "SourceB enqueue address agrees with accepted owner", actual.probe_enqueue,
                        (line.set_index, line.tag, 6, 2))
            self.enqueued[line] = edge
        else:
            self._check(edge, "SourceB accepted payload without handshake", actual.probe_enqueue, None)

    def _responses(self, edge, actual):
        if actual.probe_ack is not None:
            set_index, *_ = actual.probe_ack
            line = self.lines_by_set.get(set_index)
            assert line in self.probed and self.probed[line] < edge and line not in self.c_edges, (
                edge, "C before matching B or duplicate C", actual.probe_ack
            )
            self._check(edge, "clean C ProbeAck TtoN", actual.probe_ack, (line.set_index, line.tag, 4, 1, 1))
            self._check(edge, "C error fields", actual.probe_ack_errors, (0, 0))
            self.c_edges[line] = edge
            self.c_done.add(line)
        if edge in self.ledger.read_data:
            read, _, dbid, last = self.ledger.read_data[edge]
            self._check(edge, "full read DAT and DBID", actual.data_response, (read.slot, last, 4, 2, dbid, 2))
            self._check(edge, "read DAT errors and trace", actual.data_status, (0, 0, 0))
            if last:
                self.data_done.add((read, "acquire"))
        else:
            self._check(edge, "unexpected DAT", actual.data_response, None)
        self._check(edge, "unexpected RXRSP", actual.completion_response, None)

    def _check_mixed_mainpipe(self, edge, sample):
        repl = self.ledger.replacements.get(edge)
        grant = self.ledger.grant_buffer.get(edge)
        self._check(edge, "read replacement feedback", sample.channels.replacement_feedback, repl)
        self._check(edge, "read GrantBuffer feedback", sample.channels.grant_buffer, grant)

    def _snoop_response(self, edge, sample):
        response = sample.channels.snoop_response
        if response is not None:
            line = self.lines_by_set[sample.channels.pipe_task[2]]
            self._check(edge, "full SnpResp DBID", response[2], line.snoop_id)
        super()._snoop_response(edge, sample)

    def finish(self):
        lines = set(self.ledger.lines)
        assert self.next_edge == self.ledger.replay.length and not self.live
        assert set(self.snoop_allocations) == set(self.enqueued) == set(self.probed) == lines
        assert set(self.c_edges) == set(self.replied) == lines
        assert set(self.txreq) == self.data_done == self.comp_ack == self.read_task == self.reads
        assert self.retired == self.reads | {(line, "snoop") for line in lines}
        if self.ledger.replay.held:
            assert self.peak_depth == self.peak_half == 4
            assert {1393, 1401, 1408} <= set(self.full_edges)
            for first, second in zip(range(1409, 1413), range(1410, 1414)):
                _, candidates, accepted = self.pending_windows[first]
                _, remaining, _ = self.pending_windows[second]
                assert len(accepted) == 1 and set(remaining) == set(candidates) - set(accepted), (
                    first, "SourceB lost an unselected obligation or reissued accepted owner",
                    candidates, accepted, remaining,
                )
        else:
            assert self.peak_depth == self.peak_half == 1 and not self.full_edges

    def check_parent_acquires(self, events):
        # Parent order 363 compares A at the pre-Step monitor, after the drive
        # and RefreshComb. The request edge is the producer's edge, not the
        # adjacent tick at which the same payload remains visible in the FST.
        for read, (edge, *request) in zip(self.ledger.fills.reads, events, strict=True):
            self._check(edge, "parent A acceptance edge", edge, read.issue)
            self._check(edge, "parent A NtoT", request, [6, 1, 6, read.source, read.address, 0])

    def check_parent(self, tl, chi):
        """Match the signed parent wire events to independent L1/HN obligations."""
        reads = self.ledger.fills.reads
        self.check_parent_acquires(tl["a"])
        assert tl["d"] == [(r.first_data + delay, 5, 0, r.source, 0, 0, 0, 0)
                           for r in reads for delay in (7, 8)], tl["d"]
        assert tl["e"] == [(r.first_data + 11, 0) for r in reads], tl["e"]
        assert not chi["rx_rsp"] and not chi["tx_dat"], chi
        assert len(chi["tx_req"]) == len(reads) and len(chi["rx_dat"]) == 2 * len(reads)
        acknowledgements = dict(chi["tx_rsp"])
        assert len(acknowledgements) == len(chi["tx_rsp"])

        def fields(word, locations):
            return tuple((word >> bit) & ((1 << width) - 1) for bit, width in locations)

        for index, (read, (edge, request)) in enumerate(zip(reads, chi["tx_req"], strict=True)):
            assert edge == read.issue + 5
            assert fields(request, ((4, 11), (15, 11), (26, 12), (62, 7), (69, 3),
                                    (72, 48), (122, 1), (143, 1))) == (
                0, 0, read.slot, 7, 6, read.address, 1, 1
            )
            dbid = self.ledger.fills.dbid(read)
            for beat in (0, 1):
                data_edge, data = chi["rx_dat"][2 * index + beat]
                assert data_edge == read.first_data + beat and edge < data_edge
                assert fields(data, ((4, 11), (15, 11), (26, 12), (38, 11), (49, 4),
                                     (53, 2), (55, 3), (65, 12), (79, 2),
                                     (98, 32), (130, 256), (386, 32), (418, 4))) == (
                    0, 2, read.slot, 2, 4, 0, 2, dbid, 2 * beat, 0xFFFFFFFF, 0, 0xFFFFFFFF, 0
                )
            ack = acknowledgements.pop(read.first_data + 4)
            assert fields(ack, ((4, 11), (15, 11), (26, 12), (38, 5))) == (2, 0, dbid, 2)

        lines = {p.address: p for p in self.ledger.lines}
        assert chi["rx_snp"] == [
            (line.arrival, (line.home << 4) | (line.snoop_id << 15) | (7 << 50)
             | ((line.address >> 3) << 55) | (1 << 101)) for line in lines.values()
        ], chi["rx_snp"]
        b_accepts = {}
        for edge, opcode, param, address, data in tl["b"]:
            assert address in lines and address not in b_accepts, (edge, "extra or duplicate parent B", address)
            line = lines[address]
            assert (opcode, param, data) == (6, 2, 0) and edge > line.arrival > line.fill.first_data + 11
            assert self.probed[line] <= edge, (edge, "parent B before leaf B", self.probed[line])
            b_accepts[address] = edge
        c_accepts = {}
        for edge, opcode, param, size, source, address, corrupt, data in tl["c"]:
            assert address in b_accepts and address not in c_accepts, (edge, "unauthorized or duplicate parent C")
            assert (opcode, param, size, source, corrupt, data) == (4, 1, 6, 81, 0, 0)
            assert edge == b_accepts[address] + 6 and edge <= self.c_edges[lines[address]], (
                edge, "C phase", b_accepts[address], self.c_edges[lines[address]]
            )
            c_accepts[address] = edge
        assert b_accepts.keys() == c_accepts.keys() == lines.keys()
        owed = {(line.home << 4) | (line.snoop_id << 26) | (1 << 38) | (line.snoop_id << 54): line
                for line in lines.values()}
        for edge, word in acknowledgements.items():
            line = owed.pop(word)
            assert self.c_edges[line] < self.replied[line] < edge, (edge, "parent response before leaf completion")
        assert not owed, owed
        print(f"Parent public B edges {b_accepts}; C edges {c_accepts}; "
              f"leaf B/C/reply {[(line.set_index, self.probed[line], self.c_edges[line], self.replied[line]) for line in lines.values()]}")
