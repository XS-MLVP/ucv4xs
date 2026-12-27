"""Compare observed CDP edges and keep obligations keyed by peer identity."""

from collections import deque
from dataclasses import dataclass
from itertools import chain

from toffee import Scoreboard, ScoreboardMismatch

from .model import SRAMHistory
from .transactions import BANK_WIDTHS, LINE_BYTES, RESP_FIELDS, Identity, L2Request, TlbRequest, peer_uid


class TransactionError(AssertionError):
    """Observed activity disagreed with a specified peer history."""


class CompletionError(TransactionError):
    """An explicit bounded plan ended with unsettled obligations."""


@dataclass(frozen=True, slots=True)
class Expected:
    identity: Identity
    data: TlbRequest | L2Request | tuple[TlbRequest, ...]


@dataclass(frozen=True, slots=True)
class EdgeEvents:
    reset_asserted: bool = False
    tlb_offer: Identity | None = None
    tlb_stall_edges: int | None = None
    response_identity: Identity | None = None
    pmp_identity: Identity | None = None
    mbist_reads: tuple = ()


class CDPChecker:
    def __init__(self, scenarios=()):
        self.scenarios = tuple(scenarios)
        self._scoreboard = Scoreboard("CDP payload")
        self._sram = SRAMHistory()
        self._epoch = 0
        self._reset_high = False
        self._quiet_edges = 0
        self._planned = {"tlb": deque(), "l2": deque()}
        self._unordered_l2 = False
        self._declared = set()
        self._waiting_response = {}
        self._pmp_due = {}
        self._readbacks = {}
        self._stall_edges = 0
        self._planned_at = {}
        self._offered = {}
        self._accepted = {}
        self._responses = {}
        self._completed = {}
        self._cancelled = {}
        self._peer_phases = {}
        self._sweep_active = False
        self.edge = 0

    def _identity(self, channel, uid):
        return Identity(self._epoch, channel, peer_uid(uid, channel))

    def _declare(self, channel, uid):
        identity = self._identity(channel, uid)
        if identity in self._declared:
            raise ValueError(f"duplicate transaction identity {identity}")
        self._declared.add(identity)
        return identity

    def expect(self, channel, uid, data):
        expected_type = {"tlb": TlbRequest, "l2": L2Request}[channel]
        if not isinstance(data, expected_type):
            raise TypeError(f"{channel} expected payload must be {expected_type.__name__}")
        if channel == "tlb" and data.vaddr % LINE_BYTES:
            raise ValueError("expected TLB vaddr must be a 64-byte-aligned byte address")
        identity = self._declare(channel, uid)
        self._planned[channel].append(Expected(identity, data))
        self._planned_at[identity] = self.edge
        return identity

    def expect_tlb_one_of(self, uid, requests):
        if not isinstance(requests, tuple) or not requests or any(
            not isinstance(item, TlbRequest) or item.vaddr % LINE_BYTES for item in requests
        ):
            raise ValueError("TLB retry requires explicit aligned alternatives from the input history")
        identity = self._declare("tlb", uid)
        self._planned["tlb"].append(Expected(identity, requests))
        self._planned_at[identity] = self.edge
        return identity

    def allow_l2_reordering(self):
        if self._planned["l2"]:
            raise ValueError("set L2 ordering mode before declaring handoffs")
        self._unordered_l2 = True

    def _compare(self, checkpoint, identity, expected, actual, *, detail=""):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            location = f" {detail}" if detail else ""
            raise TransactionError(
                f"{checkpoint} edge {self.edge} {identity}{location} scenarios={self.scenarios}: {error}"
            ) from error

    def _check_l2_payload(self, expected, actual):
        checkpoint = "CP-CDP-L2-RESULT"
        planned = expected.data
        identity = expected.identity
        # Decode both tag/set pairs to the same 64-byte physical-line coordinate.
        self._compare(checkpoint, identity, planned.physical_line, actual.physical_line,
                      detail="physical line (tag/set)")
        # Depth follows the planned candidate; the other fields characterize the closure.
        for field in ("depth", "vaddr", "need_t", "source", "pf_source"):
            self._compare(checkpoint, identity, getattr(planned, field), getattr(actual, field),
                          detail=field)

    @staticmethod
    def _ingress(frame):
        yield from ((f"detect{item.lane}", item.uid) for item in frame.detections)
        if frame.vpn is not None:
            yield "vpn", frame.vpn.uid
        if frame.filtering is not None:
            yield "filter", frame.filtering.uid

    @staticmethod
    def _functional_inputs(frame):
        return (frame.enable or frame.detections or frame.vpn or frame.filtering
                or frame.tlb_ready or frame.l2_ready or frame.translation
                or frame.pmp.ld or frame.pmp.mmio)

    def validate_frame(self, frame):
        """Check peer history before the driver writes any part of the frame."""
        edge = self.edge + 1
        if frame.sweep_hold and ("SC-CDP-RESET-SWEEP" not in self.scenarios or not self._sweep_active):
            raise TransactionError("CP-CDP-RESET-LOCAL: metadata hold requires an isolated active sweep")
        if frame.mbist and (self._quiet_edges < 64 or self._functional_inputs(frame)):
            raise TransactionError(
                f"CP-CDP-SRAM-ACCESS edge {edge}: requires an isolated model window after 64 quiet edges"
            )
        sram = ((f"mbist{item.bank}", item.uid) for item in frame.mbist)
        for channel, uid in chain(self._ingress(frame), sram):
            identity = self._identity(channel, uid)
            if identity in self._declared:
                raise ValueError(f"duplicate transaction identity {identity}")
        for command in frame.mbist:
            if command.read:
                self._sram.require_known(command)
        due = self._waiting_response.get(edge)
        if frame.translation is not None:
            identity = self._identity("tlb", frame.translation.uid)
            if identity != due:
                raise TransactionError(
                    f"CP-CDP-TLB-RESULT-PMP edge {edge}: response UID {identity} has no matching "
                    f"n+1 acceptance (expected {due})"
                )
        elif due is not None and not frame.reset:
            raise CompletionError(f"CP-CDP-TLB-RESULT-PMP edge {edge}: accepted {due} needs its n+1 response")

    def observe(self, snapshot, frame, written, actual_levels):
        self.edge = snapshot.edge
        unknown = [
            (key, wanted, got)
            for (key, wanted), got in zip(written, actual_levels, strict=True)
            if wanted != got
        ]
        if unknown:
            key, wanted, got = unknown[0]
            raise TransactionError(f"CDP drive sample edge {self.edge} {key}: expected {wanted}, got {got}")
        before = snapshot.before
        self._sweep_active = bool((snapshot.internal_after or {}).get("sweep", {}).get("active"))
        if frame.sweep_hold:
            pre = snapshot.internal_before
            if (not pre or not pre.get("sweep", {}).get("active")
                    or pre.get("query", {}).get("valid") or before.tlb_request or before.l2_request):
                raise TransactionError("CP-CDP-RESET-LOCAL: metadata hold edge is outside the isolated sweep")
        if before.reset:
            asserted = not self._reset_high
            if asserted:
                self._new_epoch()
            self._reset_high = True
            return EdgeEvents(reset_asserted=asserted)
        self._reset_high = False

        for channel, uid in self._ingress(frame):
            self._offered[self._declare(channel, uid)] = self.edge

        response = self._waiting_response.get(self.edge)
        pmp = self._pmp_due.get(self.edge)
        self._check_tlb_response(frame, before)
        tlb_offer, stalls = self._check_request("tlb", before.tlb_request, snapshot.tlb_fire)
        self._check_request("l2", before.l2_request, snapshot.l2_fire)
        readbacks = tuple(self._readbacks.get(self.edge, ()))
        self._mbist(frame, snapshot)
        if self._functional_inputs(frame) or before.tlb_request or before.l2_request:
            self._quiet_edges = 0
            self._sram.clear()
        elif not frame.mbist:
            self._quiet_edges += 1
        return EdgeEvents(
            tlb_offer=tlb_offer, tlb_stall_edges=stalls, response_identity=response,
            pmp_identity=pmp, mbist_reads=tuple(identity for identity, _, _ in readbacks),
        )

    def _check_request(self, channel, offer, fire):
        plan = self._planned[channel]
        if offer is None:
            if channel == "tlb" and self._stall_edges:
                raise TransactionError(f"CP-CDP-TLB-REQUEST edge {self.edge}: stalled offer disappeared")
            return None, None
        checkpoint = "CP-CDP-TLB-REQUEST" if channel == "tlb" else "CP-CDP-L2-RESULT"
        if not plan:
            if fire:
                raise TransactionError(f"{checkpoint} edge {self.edge}: unexpected {channel} acceptance {offer!r}")
            return None, None
        expected = plan[0]
        if channel == "l2" and fire and self._unordered_l2:
            matches = [item for item in plan if item.data.physical_line == offer.physical_line]
            if len(matches) != 1:
                raise TransactionError(
                    f"{checkpoint} edge {self.edge}: cannot resolve unique planned L2 line "
                    f"{offer.physical_line:#x} in {tuple(plan)!r}"
                )
            expected = matches[0]
        # TLB offer stability is a supplied model characterization. L2 can
        # withdraw or change an unaccepted offer; its ordered plan is for fire.
        if channel == "tlb":
            if isinstance(expected.data, tuple):
                if offer not in expected.data:
                    raise TransactionError(
                        f"{checkpoint} edge {self.edge} {expected.identity}: "
                        f"expected one of {expected.data!r}, got {offer!r}"
                    )
                expected = Expected(expected.identity, offer)
                plan[0] = expected
            self._compare(checkpoint, expected.identity, expected.data, offer)
            self._offered.setdefault(expected.identity, self.edge)
        elif fire:
            self._check_l2_payload(expected, offer)
            self._offered.setdefault(expected.identity, self.edge)
        stalls = self._stall_edges
        if not fire:
            if channel == "tlb":
                self._stall_edges += 1
            return expected.identity, stalls
        if channel == "l2" and self._unordered_l2:
            plan.remove(expected)
        else:
            plan.popleft()
        self._accepted[expected.identity] = self.edge
        if channel == "tlb":
            self._waiting_response[self.edge + 1] = expected.identity
            self._stall_edges = 0
        else:
            self._completed[expected.identity] = self.edge
        return expected.identity, stalls

    def _check_tlb_response(self, frame, before):
        phase_identity = self._pmp_due.pop(self.edge, None)
        if phase_identity is not None:
            self._peer_phases[phase_identity] = (self.edge, before.pmp)
            self._completed[phase_identity] = self.edge
        response = frame.translation
        if response is None:
            return
        due = self._waiting_response[self.edge]
        checkpoint = "CP-CDP-TLB-RESULT-PMP"
        # This compares the sampled peer input, independently of DUT consumption.
        data = tuple(getattr(response, field) for field in RESP_FIELDS)
        if before.tlb_response is not None:
            self._responses[due] = self.edge
        self._compare(checkpoint, due, data, before.tlb_response)
        del self._waiting_response[self.edge]
        if response.miss:
            self._completed[due] = self.edge
        else:
            self._pmp_due[self.edge + 1] = due

    def _mbist(self, frame, snapshot):
        reads = self._readbacks.get(self.edge)
        if reads is not None:
            for identity, _, _ in reads:
                self._responses[identity] = self.edge
            while reads:
                identity, command, expected = reads[0]
                self._compare("CP-CDP-SRAM-ACCESS", identity, expected, snapshot.mbist_readback[command.bank],
                              detail=f"bank {command.bank} row {command.row}")
                self._completed[identity] = self.edge
                reads.popleft()
            del self._readbacks[self.edge]

        if frame.mbist and (snapshot.before.tlb_request or snapshot.before.l2_request):
            raise TransactionError("CP-CDP-SRAM-ACCESS: a functional offer is live in the MBIST window")
        for command in frame.mbist:
            identity = self._declare(f"mbist{command.bank}", command.uid)
            self._offered[identity] = self.edge
            result = self._sram.apply(command)
            if command.read:
                # Freeze the word and coordinates at the trigger, independent of later writes.
                self._readbacks.setdefault(self.edge + 1, deque()).append((identity, command, result))

    def _new_epoch(self):
        for identity in self.outstanding():
            self._cancelled[identity] = self.edge
        for plan in self._planned.values():
            plan.clear()
        self._waiting_response.clear()
        self._pmp_due.clear()
        self._readbacks.clear()
        self._sram.clear()
        self._epoch += 1
        self._stall_edges = 0
        self._quiet_edges = 0

    def outstanding(self):
        return tuple(
            identity
            for group in (
                (entry.identity for entries in self._planned.values() for entry in entries),
                self._waiting_response.values(),
                self._pmp_due.values(),
                (identity for reads in self._readbacks.values() for identity, _, _ in reads),
            )
            for identity in group
        )

    def require_complete(self):
        if pending := self.outstanding():
            details = ", ".join(
                f"{identity}: " + ("accepted; completion due" if identity in self._accepted else
                                   "readback due" if identity.channel.startswith("mbist") else
                                   "planned; no acceptance")
                for identity in pending
            )
            raise CompletionError(f"CDP finish edge {self.edge}: outstanding {details}")

    def history(self):
        return {
            "planned": tuple(self._planned_at.items()),
            "offered": tuple(self._offered.items()),
            "accepted": tuple(self._accepted.items()),
            "responses": tuple(self._responses.items()),
            "completed": tuple(self._completed.items()),
            "cancelled": tuple(self._cancelled.items()),
            "pmp_phases": tuple(self._peer_phases.items()),
            "outstanding": self.outstanding(),
        }

@dataclass(frozen=True, slots=True)
class DetectionHalf:
    uid: str
    half: int
    data: bytes
    depth: int
    hit: bool


class DetectionHistory:
    """Reconcile native queue movement and slot consumers with original bytes."""

    def __init__(self, *, slots=False):
        self._queues = [deque() for _ in range(4)]
        self.slots = slots
        self.committed = []
        self.consumed = []
        self.writes = []
        self.boundaries = set()
        self._pipeline = {}

    def observe(self, sample, detections=()):
        before, after = sample.internal_before, sample.internal_after
        input_by_lane = {item.lane: item for item in detections}
        grants = []
        for lane, queue in enumerate(self._queues):
            name = f"detect{lane}"
            pre, post = before[name], after[name]
            count = (pre["tail"] - pre["head"]) % 16
            assert count == len(queue), (sample.edge, name, count, tuple(queue))
            assert pre["valid"] == bool(queue), (sample.edge, name, pre, tuple(queue))
            commit = (post["tail"] - pre["tail"]) % 16
            take = bool(pre["ready"] and pre["valid"])
            assert (post["head"] - pre["head"]) % 16 == take, (sample.edge, name, pre, post)
            if take:
                half = queue.popleft()
                assert (pre["data"], pre["depth"], pre["hit"]) == (
                    int.from_bytes(half.data, "little"), half.depth, half.hit,
                ), (sample.edge, name, half, pre)
                self.consumed.append((sample.edge, half))
                grants.append(half)
            offer = input_by_lane.get(lane)
            writes = (pre["write0"], pre["write1"])
            if offer is not None:
                self.writes.append((sample.edge, offer.uid, writes, commit))
                self.boundaries.add((8 - count, take, writes, commit))
            assert commit == 2 * writes[1], (sample.edge, name, writes, pre, post)
            if commit:
                assert offer is not None and sample.before.enable, (sample.edge, name, pre)
                assert writes == (1, 1), (sample.edge, name, writes)
                for half_index in range(2):
                    start = half_index * 32
                    half = DetectionHalf(offer.uid, half_index, offer.line[start:start + 32],
                                         offer.depth, offer.hit)
                    queue.append(half)
                    self.committed.append((sample.edge, half))
        assert len(grants) <= 1, (sample.edge, grants)
        if self.slots:
            self._compare_slots(sample, grants[0] if grants else None)

    def _compare_slots(self, sample, current):
        previous = self._pipeline.pop(sample.edge - 2, None)
        last = self._pipeline.get(sample.edge - 1)
        for slot in range(4):
            observed = sample.internal_before[f"slot{slot}"]
            sampled_after = sample.internal_after[f"slot{slot}"]
            assert observed["valid"] == (current is not None), (sample.edge, slot, current, observed)
            for half, valid, data in ((last, "s1", "s1_data"),
                                      (previous, "s2", "s2_data")):
                assert observed[valid] == (half is not None), (sample.edge, slot, valid, half, observed)
                if half is not None:
                    word = int.from_bytes(half.data[slot * 8:(slot + 1) * 8], "little")
                    assert observed[data] == word, (sample.edge, slot, half, word, observed[data])
            if current is not None:
                word = int.from_bytes(current.data[slot * 8:(slot + 1) * 8], "little")
                assert (sampled_after["s1"], sampled_after["s1_data"]) == (1, word), (
                    sample.edge, slot, current, word, sampled_after,
                )
                assert (observed["depth"], observed["hit"]) == (current.depth, current.hit)
        if current is not None:
            self._pipeline[sample.edge] = current

    def require_complete(self):
        assert all(not queue for queue in self._queues) and not self._pipeline, (
            tuple(map(tuple, self._queues)), self._pipeline,
        )
        assert sorted(half.uid + "/" + str(half.half) for _, half in self.committed) == sorted(
            half.uid + "/" + str(half.half) for _, half in self.consumed
        )


class DegreeHistory:
    """Check submitted degree branches against byte arithmetic and lane order."""

    def __init__(self):
        self._queues = [deque() for _ in range(4)]
        self._source = {}
        self._allocation = 0
        self.boundaries = set()
        self.grants = []
        self.commits = []
        self.contention = set()
        self._last_edge = None

    def observe(self, sample, detection_half=None):
        before, after = sample.internal_before, sample.internal_after
        origin = self._source.pop(sample.edge - 3, None)
        if detection_half is not None:
            self._source[sample.edge] = detection_half
        contenders = []
        gains = []
        for lane, queue in enumerate(self._queues):
            group = f"degree{lane}"
            pre, post, slot = before[group], after[group], before[f"slot{lane}"]
            count = (pre["tail"] - pre["head"]) % 16
            assert len(queue) == count and pre["valid"] == bool(queue), (sample.edge, group, pre, queue)
            if queue:
                contenders.append(lane)
            take = bool(pre["ready"] and pre["valid"])
            assert (post["head"] - pre["head"]) % 16 == take, (sample.edge, group, pre, post)
            if take:
                uid, address, depth = queue.popleft()
                assert (pre["address"], pre["depth"]) == (address, depth), (sample.edge, uid, pre)
                gains.append((lane, uid, address, depth))
            writes = tuple(pre[f"write{i}"] for i in range(3))
            commit = (post["tail"] - pre["tail"]) % 16
            assert commit == 3 * writes[-1], (sample.edge, group, writes, pre, post)
            if slot["candidate"]:
                assert origin is not None, (sample.edge, group, slot)
                word = int.from_bytes(origin.data[lane * 8:(lane + 1) * 8], "little")
                assert slot["address"] == word % (1 << 50), (sample.edge, group, origin.uid, word, slot)
                self.boundaries.add((8 - count, take, writes, commit))
                if commit:
                    assert writes == (1, 1, 1)
                    for branch in range(3):
                        uid = f"{origin.uid}/{origin.half}/{lane}/{branch}/{self._allocation}"
                        self._allocation += 1
                        address = (word + branch * LINE_BYTES) % (1 << 50)
                        queue.append((uid, address, slot["candidate_depth"]))
                        self.commits.append((sample.edge, uid, address, slot["candidate_depth"]))
            else:
                assert not any(writes) and not commit, (sample.edge, group, writes, commit)
        assert len(gains) == bool(contenders), (sample.edge, gains, contenders)
        self.contention.add(len(contenders))
        consumer = before["send"]
        assert consumer["valid"] == bool(gains), (sample.edge, gains, consumer)
        if gains:
            lane, uid, address, depth = gains[0]
            assert (consumer["address"], consumer["depth"]) == (address, depth), (sample.edge, uid, consumer)
            self.grants.append((sample.edge, lane, uid, address, depth))

    def require_complete(self):
        assert all(not queue for queue in self._queues) and not self._source
        assert sorted(item[1] for item in self.commits) == sorted(item[2] for item in self.grants)


class TrainingHistory:
    """Track the two distinct observed FIFO commit/consume boundaries."""

    FIELDS = {
        "vpn": ("vaddr", "hit", "pf_source"),
        "filter": ("tag", "set", "evict_tag", "evict_set", "filter_hit", "filter_evict"),
    }

    def __init__(self, branch):
        self.branch = branch
        self._queue = deque()
        self.accepted = []
        self.taken = []
        self.rejected = []
        self.states = set()

    @property
    def head(self):
        return self._queue[0] if self._queue else None

    def observe(self, sample, item=None):
        pre, post = sample.internal_before[self.branch], sample.internal_after[self.branch]
        count = (pre["tail"] - pre["head"]) % 8
        if not count and pre["maybe_full"]:
            count = 8
        assert count == len(self._queue), (sample.edge, self.branch, pre)
        self.states.add((count, bool(pre["take"]), bool(pre["write"]), item is not None))
        storage = sample.internal_before.get(self.branch + "_storage")
        if storage is not None:
            assert storage["read"] == 1, (sample.edge, self.branch, storage)
        if pre["take"]:
            assert self._queue, (sample.edge, self.branch, pre)
            old = self._queue.popleft()
            if storage is not None:
                for key in ("tag", "set") if self.branch == "vpn" else ("vaddr",):
                    assert storage[key] == getattr(old, key), (sample.edge, old.uid, key, storage)
            fields = self.FIELDS[self.branch]
            assert tuple(pre[field] for field in fields) == tuple(getattr(old, field) for field in fields), (
                sample.edge, self.branch, old, pre,
            )
            self.taken.append((sample.edge, old))
        assert (post["head"] - pre["head"]) % 8 == pre["take"]
        assert (post["tail"] - pre["tail"]) % 8 == pre["write"]
        if pre["write"]:
            assert item is not None and sample.before.enable, (sample.edge, self.branch, pre)
            self._queue.append(item)
            self.accepted.append((sample.edge, item))
        elif item is not None:
            self.rejected.append((sample.edge, item))

    def require_complete(self):
        assert not self._queue, (self.branch, tuple(self._queue))
        assert [item.uid for _, item in self.accepted] == [item.uid for _, item in self.taken]


class FilterHistory:
    """Associate real shared accepts with the following bank read and consumer."""

    groups = ("filter", "query", "table", "route", "filter_pipe", "send", "sweep",
              "bank0", "bank1", "bank2", "bank0_read", "bank1_read", "bank2_read")

    def __init__(self):
        self.ingress = TrainingHistory("filter")
        self._expected_train = deque()
        self._pending = None
        self._training_result = None
        self._memory = {}
        self.accepted = []
        self.consumed = []
        self.writes = []
        self.blocks = []
        self.sweep = []
        self.readbacks = []
        self.results = []
        self._sending = {}

    @staticmethod
    def coordinates(item):
        tag = item.evict_tag if item.filter_evict else item.tag
        index = item.evict_set if item.filter_evict else item.set
        return tag >> 8, (tag >> 2) % 64, (tag % 4) * 16 + index // 64

    def observe(self, sample, item=None):
        pre = sample.internal_before
        if sample.before.reset:
            assert self._pending is None
            return
        self.ingress.observe(sample, item)
        if self.ingress.taken and self.ingress.taken[-1][0] == sample.edge:
            self._expected_train.append(self.ingress.taken[-1][1])

        q, table, route = (pre[group] for group in ("query", "table", "route"))
        assert table["response"] == (self._pending is not None), (sample.edge, table, self._pending)
        expected_routes = tuple(self._pending is not None and self._pending[1] == owner
                                for owner in ("train", "send"))
        assert (route["train"], route["send"]) == expected_routes, (sample.edge, route, self._pending)
        assert (pre["filter_pipe"]["consume"], pre["send"]["consume"]) == expected_routes, (
            sample.edge, self._pending, pre["filter_pipe"], pre["send"],
        )
        train_response = None
        if self._pending is not None:
            accepted_at, owner, group, uid, expected_words = self._pending
            observed = tuple(sample.internal_after[f"bank{bank}"]["readback"]
                             for bank in range(3))
            assert sample.mbist_readback == observed, (sample.edge, group, sample.mbist_readback, observed)
            self.readbacks.append((sample.edge, group, observed))
            for bank, slices in enumerate(expected_words):
                width = BANK_WIDTHS[bank] // 4
                for way, expected in enumerate(slices):
                    if expected is not None:
                        actual = (observed[bank] >> (width * way)) % (1 << width)
                        assert actual == expected, (sample.edge, uid, bank, way, expected, actual)
            for branch, path in (("train", "filter_pipe"), ("send", "send")):
                active = branch == owner
                for way in range(4):
                    word = (observed[0] >> (25 * way)) % (1 << 25)
                    actual = pre[path]
                    expected = (word >> 24, word % (1 << 24)) if active else (0, 0)
                    assert (actual[f"valid{way}"], actual[f"tag{way}"]) == expected, (
                        sample.edge, uid, branch, way, expected, actual,
                    )
            if owner == "train":
                tag, expected_group, offset = self.coordinates(uid)
                pipe = pre["filter_pipe"]
                assert (pipe["consume_tag"], pipe["consume_group"], pipe["consume_offset"]) == (
                    tag, expected_group, offset,
                ), (sample.edge, uid, pipe)
                train_response = uid, observed
            else:
                slot = pre["send"]["query_slot"]
                assert slot not in self._sending, (sample.edge, slot, self._sending)
                self._sending[slot] = uid, sample.edge + 1
            self.consumed.append((sample.edge, accepted_at, owner, group, uid))

        send = pre["send"]
        if send["result"]:
            slot = send["result_slot"]
            uid, due = self._sending.pop(slot)
            assert due == sample.edge, (uid, due, sample.edge)
            assert sample.l2_fire == bool(send["allows_l2"] and sample.before.l2_ready)
            assert bool(send["release"]) == (sample.l2_fire or not send["allows_l2"])
            self.results.append((sample.edge, uid, slot, bool(send["allows_l2"]),
                                 bool(send["release"]), sample.before.l2_request))

        handoffs = [owner for owner in ("train", "send") if q[f"{owner}_valid"] and q[f"{owner}_ready"]]
        assert len(handoffs) == bool(q["valid"] and q["ready"]), (sample.edge, q, handoffs)
        bank_reads = [pre[f"bank{bank}_read"]["valid"] for bank in range(3)]
        assert bank_reads == [bool(handoffs)] * 3, (sample.edge, handoffs, bank_reads)
        if q["valid"] and not handoffs:
            self.blocks.append((sample.edge, bool(table["train_proposal"]),
                                bool(pre["sweep"]["active"]), bool(table["response"])))
        self._pending = None
        if handoffs:
            owner = handoffs[0]
            group = q[f"{owner}_group"]
            assert q["chosen"] == (owner == "send") and q["group"] == group, (sample.edge, q)
            if owner == "train":
                assert self._expected_train, (sample.edge, q)
                uid = self._expected_train.popleft()
                assert self.coordinates(uid)[1] == group, (sample.edge, uid, q)
            else:
                uid = f"send-query/{sample.edge}"
            expected_words = tuple(self._memory.get((bank, group), (None,) * 4) for bank in range(3))
            self._pending = sample.edge, owner, group, uid, expected_words
            self.accepted.append((sample.edge, owner, group, uid))
            for bank in range(3):
                port = pre[f"bank{bank}"]
                assert (port["en"], port["write"], port["row"]) == (1, 0, group), (sample.edge, bank, port)

        for bank in range(3):
            port = pre[f"bank{bank}"]
            if not (port["en"] and port["write"] and port["mask"]):
                continue
            row, mask, data = (port[name] for name in ("row", "mask", "data"))
            if pre["sweep"]["active"] and bank == 0:
                assert (row, mask, data) == (pre["sweep"]["row"], 15, 0), (sample.edge, port)
                self.sweep.append((sample.edge, row))
            else:
                assert table["train_write"] and self._training_result is not None, (sample.edge, bank)
                training_item, old_words = self._training_result
                tag, expected_row, offset = self.coordinates(training_item)
                assert row == expected_row and mask.bit_count() == 1, (sample.edge, training_item, port)
                way = mask.bit_length() - 1
                width = BANK_WIDTHS[bank] // 4
                word = (data >> (width * way)) % (1 << width)
                if bank == 0:
                    assert word == (1 << 24) + tag, (sample.edge, training_item, word, tag)
                self.writes.append((sample.edge, training_item.uid, bank, row, way, offset, word))
            width = BANK_WIDTHS[bank] // 4
            key = bank, row
            previous = self._memory.get(key, (None,) * 4)
            self._memory[key] = tuple((data >> (width * way)) % (1 << width) if mask & (1 << way)
                                      else previous[way] for way in range(4))
        self._training_result = train_response

    def require_complete(self):
        self.ingress.require_complete()
        assert self._pending is None and not self._expected_train and not self._sending, (
            self._pending, self._expected_train, self._sending,
        )
        assert [(edge, owner, group, uid) for _, edge, owner, group, uid in self.consumed] == self.accepted


class VpnHistory:
    """Track a training FIFO UID through the accepted lookup and table update."""

    groups = ("vpn", "vpn_pipe", "vpn_table", "vpn_state")

    def __init__(self):
        self.ingress = TrainingHistory("vpn")
        self._pending = {}
        self.dispositions = []
        self.conflicts = []
        self.refresh = []

    def observe(self, sample, item=None):
        head = self.ingress.head
        self.ingress.observe(sample, item)
        pre, post = sample.internal_before, sample.internal_after
        pipe, table = pre["vpn_pipe"], pre["vpn_table"]
        main, tag = pipe["head_main"], pipe["head_tag"]
        matches = tuple(stage for stage in range(1, 5) if pipe[f"valid{stage}"] and
                        (pipe[f"main{stage}"], pipe[f"tag{stage}"]) == (main, tag))
        if head is not None and not pre["vpn"]["take"] and pipe["conflict"]:
            self.conflicts.append((sample.edge, head.uid, matches, main, tag))
        if self.ingress.taken and self.ingress.taken[-1][0] == sample.edge:
            uid = self.ingress.taken[-1][1].uid
            assert not matches and not pipe["conflict"], (sample.edge, uid, pipe)
            stage = post["vpn_pipe"]
            assert (stage["valid1"], stage["main1"], stage["tag1"]) == (1, main, tag)
            self._pending[sample.edge + 4] = uid, main, tag

        due = self._pending.pop(sample.edge, None)
        assert bool(table["proposal"]) == (due is not None), (sample.edge, table, due)
        before_state, after_state = pre["vpn_state"], post["vpn_state"]
        if table["count"] == 128:
            self.refresh.append((sample.edge, due[0] if due else None))
            assert not table["write"] and post["vpn_table"]["count"] == 0
            assert before_state == after_state, (sample.edge, due)
        if due is None:
            assert not table["write"]
            return
        uid, expected_main, expected_tag = due
        assert (table["main"], table["tag"]) == (expected_main, expected_tag), (sample.edge, uid, table)
        actual_write = bool(table["write"])
        if actual_write:
            assert post["vpn_table"]["count"] == table["count"] + 1
            way, sub = table["way"], table["sub"]
            key = f"{expected_main}{way}"
            assert after_state[f"tag{key}"] == expected_tag
            assert after_state[f"valid{key}{sub}"] == 1
            assert all(value == after_state[field] for field, value in before_state.items()
                       if field[3 if field.startswith("tag") else 5:][:2] != key), (
                sample.edge, uid, expected_main, way,
            )
        else:
            assert table["count"] == 128
        self.dispositions.append((sample.edge, uid, expected_main, expected_tag, table["sub"],
                                  table["way"], actual_write, bool(table["alloc_main"]),
                                  bool(table["alloc_sub"])))

    def require_complete(self):
        self.ingress.require_complete()
        assert not self._pending, self._pending
        assert [entry[1] for entry in self.dispositions] == [item.uid for _, item in self.ingress.taken]


class ParentRetryHistory:
    """Bind each TLB response to the preceding fire and retire each mapped line once."""

    def __init__(self, pointers, first_miss, retained):
        from .model import l2_handoff
        from .transactions import TlbResponse

        self.lines = {ptr + offset for ptr in pointers for offset in (0, 64, 128)}
        assert len(self.lines) == 3 * len(pointers)
        pages = sorted({va >> 12 for va in self.lines})
        self.mapping = {page: 0x80008000 + 4096 * i for i, page in enumerate(pages)}
        self.remaining = {
            l2_handoff(va, TlbResponse("planned", self.mapping[va >> 12]), depth=3): va
            for va in self.lines
        }
        self.attempts = dict.fromkeys(pages, 0)
        self.first_miss = first_miss
        self.translated = set()
        self.due = self.stalled = self.previous = None
        self.retained = retained
        self.slots = set()
        self.events = []

    def observe(self, edge, request, ready, response, offer, l2_ready, arb):
        assert (response is None) == (self.due is None), (edge, response, self.due)
        if response is not None:
            issued, va = self.due
            page = va >> 12
            miss, pa = response
            assert issued + 1 == edge and miss == (self.first_miss and self.attempts[page] == 1)
            if not miss:
                assert pa == self.mapping[page] + (va & 4095), (edge, va, pa)
                self.translated.add(page)
            self.due = None
        if request is not None:
            va, prefetch = request
            assert ready and prefetch == 1 and va in self.lines, (edge, request)
            page = va >> 12
            assert page not in self.translated
            self.attempts[page] += 1
            self.due = edge, va
            self.events.append((edge, "tlb", va, arb))
        if self.stalled is not None:
            assert offer == self.stalled, (edge, self.stalled, offer)
        if offer is not None:
            assert offer in self.remaining, (edge, offer, self.remaining)
            assert self.remaining[offer] >> 12 in self.translated
            self.stalled = None if l2_ready else offer
            if l2_ready:
                self.events.append((edge, "L2", self.remaining.pop(offer)))

        valid, chosen, pending, selected, local_ready, local_va = arb
        if selected & 0x14 and selected not in self.slots:
            assert pending == selected == self.retained, (edge, arb)
            # L2Top replay ticks 6667 and 6669 have different winning slots.
            # The registered external request follows the low arbiter fire.
            mask, winner = {4: (0x06, 0x02), 16: (0x14, 0x04)}[selected]
            assert self.previous == (edge - 1, mask, winner, 1, 0x8000005000), self.previous
            assert request == (self.previous[-1], 1) and ready, (edge, request)
            self.slots.add(selected)
        self.previous = (edge, valid, chosen, local_ready, local_va)

    def finish(self):
        assert self.due is None and self.stalled is None and not self.remaining
        assert self.attempts == dict.fromkeys(self.mapping, 2 if self.first_miss else 1)
        assert self.slots == ({self.retained} if self.retained else set())
        print("Parent replay accepted requests and low arbiter masks", self.events)
