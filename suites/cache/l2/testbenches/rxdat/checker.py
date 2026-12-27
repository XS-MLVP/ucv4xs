"""Compare one RXDAT window and account for both lane obligations."""

from dataclasses import dataclass, fields

from toffee import Scoreboard

from suites.cache.l2.testbenches.rxdat.model import predict
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, WindowKey, WindowObservation


@dataclass(frozen=True, slots=True)
class Difference:
    lane: str
    kind: str
    field: str
    expected: int
    observed: int

    def __str__(self):
        return f"{self.lane}.{self.field} {self.kind}: expected {self.expected:#x}, observed {self.observed:#x}"


@dataclass(slots=True)
class LaneCounts:
    expected: int = 0
    observed: int = 0
    compared: int = 0
    missing: int = 0
    extra: int = 0


class RxdatChecker:
    """Correlate stable windows by input-side identity and compare full payloads."""

    def __init__(self):
        self._scoreboard = Scoreboard("rxdat")
        self._pending = None
        self._last_key = None
        self._last_idle = False
        self._first_mismatch = None
        self.windows = 0
        self.response = LaneCounts()
        self.refill = LaneCounts()

    def expect(self, key: WindowKey, beat: DatBeat):
        if self._pending is not None:
            raise AssertionError(f"unfinished RXDAT observation {self._pending[0]}")
        if key.ordinal != self.windows or key.txn_id != beat.txn_id:
            raise AssertionError(f"invalid RXDAT offered window identity {key}")
        self._pending = key, beat, predict(beat)

    def observe(self, observation: WindowObservation) -> tuple[Difference, ...]:
        if self._pending is None:
            category = "duplicate" if observation.key == self._last_key else "unexpected"
            raise AssertionError(f"{category} RXDAT observation {observation.key}")
        key, beat, expected = self._pending
        if observation.key != key:
            raise AssertionError(f"misaligned RXDAT observation {observation.key}; expected {key}")

        differences = [
            Difference("input", "field mismatch", spec.name, getattr(beat, spec.name),
                       getattr(observation.input, spec.name))
            for spec in fields(DatBeat)
            if getattr(beat, spec.name) != getattr(observation.input, spec.name)
        ]
        self._compare_lane("response", expected.response, observation.response, self.response, differences)
        self._compare_lane("refill", expected.refill, observation.refill, self.refill, differences)
        self._pending = None
        self._last_key = key
        self._last_idle = not beat.valid and not observation.response.valid and not observation.refill.valid
        self.windows += 1
        result = tuple(differences)
        if result and self._first_mismatch is None:
            self._first_mismatch = key, result
        return result

    @staticmethod
    def _compare_lane(lane, expected, actual, counts, differences):
        wants_valid = expected is not None
        counts.expected += wants_valid
        counts.observed += actual.valid
        if wants_valid != bool(actual.valid):
            counts.missing += wants_valid
            counts.extra += not wants_valid
            kind = "missing" if wants_valid else "extra"
            differences.append(Difference(lane, kind, "valid", int(wants_valid), actual.valid))
        elif wants_valid:
            counts.compared += 1
            for spec in fields(expected):
                want = getattr(expected, spec.name)
                got = getattr(actual, spec.name)
                if want != got:
                    differences.append(Difference(lane, "field mismatch", spec.name, want, got))

    def require_match(self, key: WindowKey, differences: tuple[Difference, ...]):
        try:
            self._scoreboard.check(expected=(), actual=differences)
        except AssertionError as exc:
            raise AssertionError(self._failure_message(key, differences)) from exc
        if differences:
            raise AssertionError(self._failure_message(key, differences))

    @staticmethod
    def _failure_message(key, differences):
        return f"RXDAT {key}: " + ", ".join(str(difference) for difference in differences)

    def finish(self):
        """Reconcile all end-of-window obligations without issuing a drive."""
        if self._pending is not None:
            raise AssertionError(f"unfinished RXDAT observation {self._pending[0]}")
        if not self._last_idle:
            raise AssertionError("RXDAT requires an explicitly observed inactive terminal window")
        for lane, counts in (("response", self.response), ("refill", self.refill)):
            if not counts.expected == counts.observed == counts.compared or counts.missing or counts.extra:
                raise AssertionError(f"RXDAT unbalanced {lane} observations: {counts}")
        if self._first_mismatch is not None:
            raise AssertionError(self._failure_message(*self._first_mismatch))


def check_line_completion(requests, returns, axi_data, req_edge, last_edge, *, address=0x80000000):
    """Check one accepted 64-byte lane 2 Get against independent low and high beats."""
    if len(requests) != 1:
        raise AssertionError(f"Get count {len(requests)}")
    get = requests[0]
    if (get.valid, get.ready) != (1, 1) or not 0 < get.edge < req_edge:
        raise AssertionError(f"Get acceptance {get}")
    if (get.lane, get.opcode, get.source, get.size, get.address, get.corrupt) != (
        2, 4, 0, 6, address, 0
    ):
        raise AssertionError(f"Get stimulus {get}")

    beats = (1 << get.size) // 32
    if len(axi_data) != beats or len(returns) != beats:
        raise AssertionError(f"D count expected {beats}, reference {len(axi_data)}, D {len(returns)}")
    previous = req_edge
    for index, (reply, data) in enumerate(zip(returns, axi_data, strict=True)):
        if (reply.valid, reply.ready) != (1, 1) or not previous < reply.edge <= last_edge:
            raise AssertionError(f"D acceptance {index} at {reply.edge}")
        for field in ("lane", "source", "size"):
            if getattr(reply, field) != getattr(get, field):
                raise AssertionError(f"D {field} at beat {index}: {reply} for {get}")
        if (reply.opcode, reply.denied, reply.corrupt) != (1, 0, 0):
            raise AssertionError(f"D status at beat {index}: {reply}")
        if reply.data != data:
            raise AssertionError(f"D data at beat {index}: {reply.data:#x} expected {data:#x}")
        previous = reply.edge
    return previous


def check_compdata_identity(read_req, words):
    """IHI 0050E.b §2.6.1: return the original request's full identity."""
    identity = ((read_req >> 15) & 0x7FF, (read_req >> 26) & 0xFFF)
    if len(words) != 2:
        raise AssertionError(f"CompData count {len(words)}")
    wrong = [
        index for index, word in enumerate(words)
        if (((word >> 4) & 0x7FF), ((word >> 26) & 0xFFF)) != identity
    ]
    if wrong:
        raise AssertionError(f"CompData identity differs from ReadReq at beats {wrong}")


def check_refill_commits(writes, reads, other_writes, storage_samples, *,
                        slot, axi_data, consumption_edges, completion_edge):
    """Check the isolated overlap Get with no other authorized refill writes."""
    if len(axi_data) != 2 or len(writes) != 2:
        raise AssertionError(f"refill count AXI={len(axi_data)} writes={len(writes)}")
    if tuple(write.edge for write in writes) != consumption_edges:
        raise AssertionError("refill consumption edges")
    if other_writes:
        raise AssertionError(f"second refill port active at {other_writes}")

    previous = None
    for index, (write, data) in enumerate(zip(writes, axi_data, strict=True)):
        if (write.slot, write.mshr) != (slot, slot):
            raise AssertionError(f"refill slot at beat {index}")
        if write.position != index * 2:
            raise AssertionError(f"refill position at beat {index}")
        if write.mask != 1 << index:
            raise AssertionError(f"refill mask at beat {index}")
        if (write.last, write.corrupt) != (index, 0):
            raise AssertionError(f"refill response at beat {index}")
        if (write.low_data, write.high_data) != (data, data):
            raise AssertionError(f"refill payload at beat {index}")
        if len(write.before) != 16 or len(write.after) != 16:
            raise AssertionError("refill storage inventory")
        if previous is not None and write.before != previous:
            raise AssertionError(f"refill inter-beat storage at beat {index}")
        before = write.before[slot]
        if before[index] == data or write.after[slot][index] != data:
            raise AssertionError(f"refill selected half at beat {index}")
        if write.after[slot][1 - index] != before[1 - index]:
            raise AssertionError(f"refill unselected half at beat {index}")
        if write.before[:slot] != write.after[:slot] or write.before[slot + 1:] != write.after[slot + 1:]:
            raise AssertionError(f"refill other slots at beat {index}")
        previous = write.after

    if len(reads) != 1:
        raise AssertionError(f"refill read count {len(reads)}")
    read = reads[0]
    line = axi_data[0] | (axi_data[1] << 256)
    if (read.slot != slot or read.data != line
            or not writes[-1].edge < read.edge < read.data_edge < completion_edge):
        raise AssertionError(f"refill readback {read}")

    # The replay validates a shared clock with consecutive rising edges two FST ticks apart.
    expected_edges = tuple(range(writes[-1].edge + 2, completion_edge + 1, 2))
    if (not expected_edges or expected_edges[-1] != completion_edge
            or tuple(sample.edge for sample in storage_samples) != expected_edges):
        raise AssertionError("incomplete refill storage window through D completion")

    initial = writes[0].before
    expected = initial[:slot] + (tuple(axi_data),) + initial[slot + 1:]
    for sample in storage_samples:
        for phase, state in (("before", sample.before), ("after", sample.after)):
            if state != expected:
                raise AssertionError(f"refill storage changed without a write at {sample.edge} ({phase})")
