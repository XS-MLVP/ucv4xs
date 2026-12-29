"""Independent empty-history oracle for public-292ba8ef6 / DefaultConfig.

The baseline and interface roles come from inputs/context/assignment.md
and the launch RTL2Spec design document, § Data and control paths
(lines 55–82). Those sources identify the boundaries and signal roles.
The independent basis for the answers is the empty producer ledger in
docs/spec/verification/mshr_ctl.md, § 空历史 Q 与独立判据.

* CASE-RESET-QUIET: verified stop and settled reset establish an empty
  ledger. The reset window checks active slots and all public send valids.
* CASE-WAIT-EMPTY: no work is eligible on any of the four channels. The
  consumer's ready is permission, so no delivery occurs on the pre-edge
  sample even if every consumer is ready.
* CASE-RSP-INVALID-IDLE / CASE-RETRY-INVALID-IDLE: disabled feedback and
  absent request identities give no confirmation, refill, query or retry.
  Invalid IDs, opcodes, DBIDs, last, retry and merge bits have no semantics.
* CASE-BYPASS-NOOP-IDLE: an address with all nested operation bits off
  requests no update and produces no index notification.
* CASE-TELEMETRY-IDLE: no active identities or eligible source events means
  zero refill, miss and performance contribution. The Q sampling contract
  compares zero only after two known non-reset quiet edges. It does not
  define a power-on value or the semantics of a nonzero statistic.

An edge number counts planned rising edges within one agent session.
There is one observation duty per edge and no input acceptance in Q.
A logical UID and allocation generation would come from a legal producer
history. An occupied physical slot, protocol ID, byte or line address,
and buffer index are different coordinates. Q has no identity to map or
latency to measure. Performance entries are event counts, not elapsed time.

The checker compares actual samples. It masks invalid payloads and the
ungated release index, and uses no fixed allocation choice or arbitration
history. Reset masks the quiet-only effects; an undefined performance sample
is a mask, while absent refill/index on a non-reset edge is a zero-valid
expectation. See the design spec for the nine OPEN requirements and the
verification spec for the deferred cases and the MSHRCtl_1 scope boundary.

Known answers for the subsequent model self-check:
* Compare default QuietCycle with ALL_READY or just tx_rsp ready in the
  same Q history. All send valids, all acceptances and all effects stay
  empty. A ready-as-acceptance rule invents four deliveries or one delivery.
* With performance defined, compare InvalidRXDAT(last=False) with
  InvalidRXDAT(last=True). Both have perf (0, 0, 0) at that edge and on the
  following edge. Counting raw last would incorrectly add a last event.
* After an explicit reset, the first two non-reset edges have perf
  (None, None) and (None, (0, 0, 0)) as their (pre, post) pairs. The next
  edge has zero on both sides. Using the post-edge window for the pre
  sample exposes the second pre sample too early. Withholding the second
  post sample misses a defined value. A second reset restarts the window.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.mshr_ctl.transactions import QuietCycle, SendObservation


@dataclass(frozen=True, slots=True)
class QuietEffects:
    """Outputs constrained in a non-reset Q window, with validity masks."""

    credit_queries: tuple[int, ...]
    refill_latency: int | None
    nested_index: int | None
    miss: bool
    perf: tuple[int, int, int] | None


@dataclass(frozen=True, slots=True)
class QuietWindow:
    """Expected state at a stable window before or after a rising edge."""

    cycle: int
    reset: bool
    active_slots: tuple[int, ...]
    sends: tuple[SendObservation, ...]
    effects: QuietEffects | None


@dataclass(frozen=True, slots=True)
class QuietEdge:
    """One planned edge's two windows and its input/output acceptance duties."""

    pre: QuietWindow
    post: QuietWindow
    input_accepts: int
    accepted_sends: tuple[str, ...]


class QuietModel:
    """Predict Q from a logical input plan after the fixture's quiet reset.

    QuietCycle represents disabled producers by construction. The driver
    and monitor must separately establish emission and check that the actual
    input vector qualifies. A model call has no clock or DUT access.
    """

    def __init__(self):
        self._cycle = 0
        self._quiet_samples = 0

    @staticmethod
    def _window(request: QuietCycle, cycle: int, *, reset: bool, quiet_samples: int) -> QuietWindow:
        ready = request.ready
        sends = (
            SendObservation("tx.req", False, bool(ready.tx_req), ()),
            SendObservation("tx.rsp", False, bool(ready.tx_rsp), ()),
            SendObservation("pipe.task", False, bool(ready.pipe_task), ()),
            SendObservation("probe.out", False, bool(ready.probe), ()),
        )
        effects = None
        if not reset:
            effects = QuietEffects(
                credit_queries=(),
                refill_latency=None,
                nested_index=None,
                miss=False,
                perf=(0, 0, 0) if quiet_samples >= 2 else None,
            )
        return QuietWindow(cycle=cycle, reset=reset, active_slots=(), sends=sends, effects=effects)

    def reset_window(self, request: QuietCycle) -> QuietWindow:
        """Predict the stable reset assertion window without consuming an edge."""
        if type(request) is not QuietCycle:
            raise TypeError("QuietModel requires a QuietCycle input plan")
        return self._window(request, self._cycle, reset=True, quiet_samples=0)

    def advance(self, request: QuietCycle, *, reset: bool = False) -> QuietEdge:
        """Predict and record one rising edge from its input plan."""
        if type(request) is not QuietCycle:
            raise TypeError("QuietModel requires a QuietCycle input plan")
        if type(reset) is not bool:
            raise TypeError("QuietModel reset must be bool")

        cycle = self._cycle + 1
        pre = self._window(request, cycle, reset=reset, quiet_samples=self._quiet_samples)
        quiet_samples = 0 if reset else self._quiet_samples + 1
        post = self._window(request, cycle, reset=reset, quiet_samples=quiet_samples)
        self._cycle = cycle
        self._quiet_samples = quiet_samples
        return QuietEdge(pre=pre, post=post, input_accepts=0, accepted_sends=())


def expected_clean_probe(replay, edge):
    """Project the bounded producer and protocol schedule onto MSHRCtl.

    The fixed edge numbers and encodings are sample constraints from the
    operator review and independently written audit.py, scoped to this build.
    Source identity comes from the parent-side A events. A MSHR obligation
    follows that allocation until the live-slot willFree and next empty edge.
    """
    from suites.cache.l2.testbenches.mshr_ctl.transactions import CleanProbeSample

    ack = replay.ack_edge
    meta_write = ack + 1
    completion = ack + 17
    first_live = 1066 <= edge <= 1081
    second_live = 1097 <= edge <= completion + 2
    live = first_live or second_live
    line = (0, 8200)
    address = line[1] << 16
    alloc = {
        1065: (*line, 6, 64),   # parent A at 1063, cold NtoT
        1096: (*line, 12, 81),  # parent A at 1094, CBOClean
    }
    tasks = {
        1077: (1, 0, *line, 5, 64, 0, 1),        # GrantData
        meta_write: (1, 0, *line, 0, 0, 1, 1),   # metadata write
        completion + 1: (1, 0, *line, 8, 81, 1, 0),  # CBO completion
    }
    requests = {
        1066: (1, 0, 7, address, 1, 1),           # ReadUnique
        meta_write + 1: (1, 0, 8, address, 1, 0),  # CleanShared
    }
    # In the second generation T is retained until the no-data TtoB ack.
    # The ensuing write consumes the pending metadata update before TXREQ.
    wait = (int(edge > ack), int(edge != meta_write), 1,
            2 if edge <= ack else 3) if second_live else None
    return CleanProbeSample(
        active_slots=(0,) if live else (),
        next_slot=int(live),
        active_line=(*line, int(edge in (1081, completion + 2)), int(second_live))
        if live else None,
        cmo_wait=wait,
        allocation=alloc.get(edge),
        data_response=(0, edge - 1075, 4, 2, 0, 2) if edge in (1075, 1076) else None,
        completion_response=(0, 4, 2) if edge == completion else None,
        probe_ack=(*line, 4, 0, 1) if edge == ack else None,
        probe_enqueue=(*line, 6, 1) if edge == 1097 else None,
        probe_send=(1, 6, 1, address, 0) if edge == 1098 else None,
        txreq=requests.get(edge),
        txrsp=(1, 2, 0, 2) if edge == 1076 else None,
        pipe_task=tasks.get(edge),
        refill_latency=11 if edge == 1076 else None,
    )


@dataclass(frozen=True)
class CapacityRead:
    """One controlled producer obligation with a unique lifetime and line."""

    slot: int
    generation: int
    set_index: int
    issue: int
    first_data: int

    @property
    def tag(self):
        return self.address >> 18

    @property
    def source(self):
        return 64 + self.slot

    @property
    def address(self):
        return 0x80200000 + 256 * self.set_index

    def txreq_payload(self):
        return (self.slot, 7, self.address >> 2, 1, 1)


class CapacityLedger:
    """Expected leaf projection of the controlled L1/HN schedule.

    Based on the producer schedule and independent parent audit in
    operator_inputs/mshr-capacity-20261222/{review.md,audit.py}. Fixed
    deadlines belong to this bounded history. The general allocation,
    response, probe and backpressure domains remain open.
    """

    def __init__(self, replay):
        self.replay = replay
        self.reads = (CapacityRead(0, 1, 0, 1063, 1074),) + tuple(
            CapacityRead(slot, 2 if slot == 0 else 1, slot + 1,
                         1113 + 3 * slot, 1232 + 8 * slot)
            for slot in range(replay.concurrent_reads)
        )
        self.offers = {read.issue + 3: read for read in self.reads}
        self.first_beats = {read.first_data + 1: read for read in self.reads}
        self.last_beats = {read.first_data + 2: read for read in self.reads}
        ack_slots = replay.txrsp_wait if isinstance(replay.txrsp_wait, tuple) else {
            "single": (0,),
            "same-group": (0, 1),
            "cross-group": (7, 8),
            "high-same-group": (8, 9),
        }.get(replay.txrsp_wait, ())
        ack_reads = tuple(self.reads[slot + 1] for slot in ack_slots)
        self._peer_dbids = {}
        if replay.peer_dbids is not None:
            self._peer_dbids = dict(zip(ack_reads, replay.peer_dbids, strict=True))
        if replay.slot0_dbids is not None:
            self._peer_dbids = dict(zip(self.reads[:2], replay.slot0_dbids, strict=True))
        # All concurrent reads target Home 2. The warm-up generation and its
        # GrantBuffer window have closed before the concurrent batch starts.
        if replay.last_read_dbid is not None:
            self._peer_dbids[self.reads[-1]] = replay.last_read_dbid
        live_dbids = {self.dbid(read) for read in self.reads[1:]}
        if len(live_dbids) != replay.concurrent_reads:
            raise ValueError("peer DBID collides with an outstanding Home 2 read")
        self.ack_wait_edges = range(0)
        self.ack_dat_move = None
        if ack_reads:
            first_data = ack_reads[0].first_data + 1
            self.ack_wait_edges = range(first_data + 1, first_data + 3)
            if len(ack_reads) == 2:
                second = ack_reads[1]
                original = second.first_data + 1
                early = first_data + 2
                self.first_beats[early] = self.first_beats.pop(original)
                self.ack_dat_move = original, early, second.slot
        self.mainpipe_dat_move = None
        if replay.mainpipe_wait == "cross-group":
            # Slot 8's pair fits after slot 6 and before slot 7.
            earlier_read, moved_read = self.reads[7], self.reads[9]
        elif replay.mainpipe_low_pair is not None:
            first_slot = replay.mainpipe_low_pair
            earlier_read, moved_read = self.reads[first_slot + 1:first_slot + 3]
        else:
            moved_read = None
        if moved_read is not None:
            # The controlled Home moves both beats into the idle gap after
            # earlier_read with no response interleaving.
            original = moved_read.first_data + 1
            earlier = earlier_read.first_data + 5
            self.first_beats[earlier] = self.first_beats.pop(original)
            self.last_beats[earlier + 1] = self.last_beats.pop(original + 1)
            self.mainpipe_dat_move = original, earlier, moved_read.slot
        self.responses = {**self.first_beats, **self.last_beats}
        self.retry_read = self.reads[1] if replay.read_retry and not replay.dual_read_retry else None
        # The controlled HN can authorize while another cold read is
        # admitted, after RetryAck has created the original read's query.
        self.retry_ack_edge = 1128
        self.competing_read = self.reads[8] if replay.retry_with_new_read else None
        self.retry_grant_edge = self.competing_read.issue + 2 if self.competing_read else 1165
        self.delayed_grant_read = self.reads[1] if replay.mainpipe_wait == "single" else None
        self.paired_grant_reads = ()
        self.mainpipe_start = None
        self.mainpipe_accepts = range(0)
        if replay.mainpipe_wait == "same-group":
            self.paired_grant_reads = self.reads[-2:]
            self.mainpipe_start = self.paired_grant_reads[0].first_data + 3
            first = self.paired_grant_reads[-1].first_data + 3
            self.mainpipe_accepts = range(first, first + 9, 8)
        if replay.mainpipe_wait == "cross-group":
            self.paired_grant_reads = self.reads[8:10]
            self.mainpipe_start = self.mainpipe_dat_move[1] + 2
            first = self.paired_grant_reads[0].first_data + 3
            self.mainpipe_accepts = range(first, first + 9, 8)
        if replay.mainpipe_low_pair is not None:
            self.paired_grant_reads = (earlier_read, moved_read)
            self.mainpipe_start = earlier_read.first_data + 3
            first = self.mainpipe_dat_move[1] + 2
            # Six edges leave room for each five-edge GrantBuffer lifetime
            # and retain the next independent read's original offer.
            self.mainpipe_accepts = range(first, first + 7, 6)
        self.retry_home = 2
        self.credit_type = replay.retry_credit_type
        self.retries = {}
        if self.retry_read is not None:
            self.retries[self.retry_read] = (self.retry_ack_edge, self.retry_grant_edge, self.credit_type)
        if replay.dual_read_retry:
            # Two distinct credit types permit unique Home 2 matches while both queries are live.
            self.retries = {self.reads[9]: (1159, 1165, 10), self.reads[10]: (1161, 1168, 15)}
        self.wait_edges = {
            None: range(0),
            "single": range(1116, 1117),
            "same-group": range(1116, 1119),
            "cross-group": range(1137, 1140),
            "high-same-group": range(1140, 1143),
            "high-same-group-9-10": range(1143, 1146),
            "high-same-group-10-11": range(1146, 1149),
            "high-same-group-11-12": range(1149, 1152),
            "high-same-group-12-13": range(1152, 1155),
            "high-same-group-13-14": range(1155, 1158),
        }[replay.txreq_wait]

    def dbid(self, read):
        # The controlled HN owns this opaque ID. Reserve a separate bank for
        # the contrast and assign unique IDs to the concurrent reads.
        default = (0xA50 | (15 - read.slot)) if self.replay.distinct_dbids else read.slot
        return self._peer_dbids.get(read, default)

    @staticmethod
    def grant_task(read, *, ready):
        return (int(ready), read.slot, read.set_index, 0x2008, 5, read.source, 0, 1), (0, 0, 0)

    def expected(self, edge, grant_accepts=None):
        from suites.cache.l2.testbenches.mshr_ctl.transactions import CapacitySample, CapacitySlot

        slots = []
        events = dict.fromkeys((
            "allocation", "data_response", "completion_response", "probe_ack",
            "probe_enqueue", "probe_send", "txreq", "txrsp", "pipe_task",
            "data_status", "grant_status", "probe_data", "probe_ack_errors",
            "replacement_feedback", "grant_buffer",
        ))
        s2, s3 = edge in (1185, 1205), edge == 1186
        for read in self.reads:
            t, f = read.issue, read.first_data
            task_delay = int(read == self.delayed_grant_read)
            task_accept = (grant_accepts or {}).get(read) if read in self.paired_grant_reads else (
                f + 3 + task_delay
            )
            s2 |= edge == t + 1 or (task_accept is not None and edge == task_accept + 2)
            s3 |= edge == t + 2 or (task_accept is not None and edge == task_accept + 3)
            retirement = task_accept + 4 if task_accept is not None else None
            if t + 3 <= edge and (retirement is None or edge <= retirement):
                slots.append(CapacitySlot(read.slot, 1, read.set_index, 0x2008,
                                          edge == retirement))
            if edge == t + 2:
                events["allocation"] = (read.set_index, 0x2008, 6, read.source, 1, 0, 0)
            if edge == t + 3:
                events["txreq"] = (1, *read.txreq_payload())
            if self.responses.get(edge) == read:
                events["data_response"] = (read.slot, int(edge in self.last_beats), 4, 2,
                                           self.dbid(read), 2)
                events["data_status"] = (0, 0, 0)  # corrupt, RespErr, TraceTag
            if edge == f + 2:
                events["txrsp"] = (1, 2, self.dbid(read), 2)
            if read not in self.paired_grant_reads and f + 3 <= edge <= task_accept:
                events["pipe_task"], events["grant_status"] = self.grant_task(
                    read, ready=edge == task_accept
                )
            if self.replay.track_read_feedback and task_accept is not None:
                if edge == task_accept + 3:
                    events["replacement_feedback"] = (read.slot, 0)  # successful replacement
                if task_accept + 4 <= edge < task_accept + 9:
                    events["grant_buffer"] = (read.set_index, 0x2008)
        snoop_slot = self.replay.concurrent_reads
        if 1187 <= edge <= 1204:
            slots.append(CapacitySlot(snoop_slot, 2, 0, 0x2008, edge == 1204))
        if edge == 1186:
            events["allocation"] = (0, 0x2008, 0, 0, 2, 7, 0x633)
        if edge == 1187:
            events["probe_enqueue"] = (0, 0x2008, 6, 2)
        if edge == 1188:
            events["probe_send"] = (1, 6, 2, 0x80200000 >> 2)
            events["probe_data"] = 0
        if edge == 1202:
            events["probe_ack"] = (0, 0x2008, 4, 1, 1)
            events["probe_ack_errors"] = (0, 0)
        if edge == 1203:
            events["pipe_task"] = (1, snoop_slot, 0, 0x2008, 0, 0, 0, 1)

        for read, (ack, _, _) in self.retries.items():
            if edge == ack:
                events["completion_response"] = (read.slot, 3, self.retry_home)

        occupancy = len(slots) + s2 + s3
        # Compare the 15/16 reservation boundary only under the audited
        # producer history. In particular, S2 can remain valid after free.
        return CapacitySample(
            slots=tuple(slots), pipeline=(s2, s3),
            block=(occupancy >= 15, occupancy >= 16),
            next_slot=(snoop_slot if edge == 1186 else None),
            snoop_response=(2, 0x633, 0x633, 1, 0) if edge == 1203 else None,
            **events,
        )


@dataclass(frozen=True)
class BurstLine:
    """One address in the independent parent L1/HN ledger."""

    index: int

    tag = 8200

    @property
    def set_index(self):
        return 1 + self.index

    @property
    def address(self):
        return 0x80200100 + 256 * self.index

    @property
    def dirty(self):
        return self.index % 2 == 0

    @property
    def snoop_id(self):
        return 0x630 + self.index

    @property
    def b_payload(self):
        return 6, 2, self.address >> 2, 0

    @property
    def c_payloads(self):
        if self.dirty:
            return ((5, 1, 0), (5, 1, 1))
        return ((4, 1, 1),)

    @property
    def snoop_reply(self):
        # DAT SnpRespData_I_PD for dirty data; RSP SnpResp_I for a clean line.
        return (4, 2, self.snoop_id, 1, 4) if self.dirty else (2, 2, self.snoop_id, 1, 0)


class SourceBBurstLedger:
    """Translate parent.md's bounded producer schedule into leaf obligations."""

    def __init__(self, replay):
        self.replay = replay
        self.lines = tuple(BurstLine(index) for index in range(4))
        self.allocations = {}
        self.read_data = {}
        self.c_beats = {}
        first_c = (1295, 1313, 1330, 1348) if replay.delay else (1242, 1260, 1277, 1295)
        for line, c_edge in zip(self.lines, first_c):
            index = line.index
            self.allocations[1065 + 40 * index] = (line, "acquire")
            self.allocations[1226 + 8 * index] = (line, "snoop")
            self.allocations[1415 + 50 * index] = (line, "get")
            for kind, start, dbid in (
                ("acquire", 1075 + 40 * index, 0xA0 + index),
                ("get", 1425 + 50 * index, 0xA4 + index),
            ):
                for beat in (0, 1):
                    self.read_data[start + beat] = (line, kind, dbid, beat)
            for beat, payload in enumerate(line.c_payloads):
                self.c_beats[c_edge + beat] = (line, payload)

    @property
    def mixed_pair(self):
        first = self.replay.mixed_window.first_line
        return self.lines[first:first + 2]

    def waiting_at(self, edge):
        if self.replay.hold_four:
            if edge in self.replay.full_hold:
                return True
            if edge in self.replay.drain_window:
                return False
        windows = ((1237, 1283), (1284, 1301), (1302, 1318)) if self.replay.delay else (
            (1245, 1248), (1253, 1265),
        )
        return any(first <= edge < stop for first, stop in windows)


@dataclass(frozen=True)
class PendingProbe:
    """A clean line granted to L1, then invalidated by one independent snoop."""

    fill: CapacityRead
    snoop_id: int
    arrival: int

    home = 2

    @property
    def set_index(self):
        return self.fill.set_index

    @property
    def tag(self):
        return self.fill.tag

    @property
    def address(self):
        return self.fill.address

    @property
    def b_payload(self):
        return 6, 2, self.address >> 2, 0

    @property
    def snoop_reply(self):
        return 2, self.home, self.snoop_id, 1, 0


class PendingProbeLedger:
    """Use the capacity fill contract and the parent L1/HN producer schedule."""

    def __init__(self, replay):
        from suites.cache.l2.testbenches.mshr_ctl.transactions import CapacityReplay

        self.replay = replay
        self.fills = CapacityLedger(CapacityReplay(14, "inner"))
        self.lines = tuple(
            PendingProbe(read, 0x630 + index, 1352 if index == 0 else 1364 + 4 * index)
            for index, read in enumerate(self.fills.reads[:9])
        )
        self.read_allocations = {read.issue + 2: read for read in self.fills.reads}
        self.read_data = {
            read.first_data + 1 + last: (read, "acquire", self.fills.dbid(read), last)
            for read in self.fills.reads for last in (0, 1)
        }
        self.replacements = {read.first_data + 6: (read.slot, 0) for read in self.fills.reads}
        self.grant_buffer = {
            read.first_data + delay: (read.set_index, read.tag)
            for read in self.fills.reads for delay in range(7, 12)
        }
