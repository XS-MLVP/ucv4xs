"""Input-side model for the public-292ba8ef6 / DefaultConfig leaf.

The confirmed transaction boundary is inputs/docs/grant_buffer.md:14–16:
D, E and H advance on their own interface qualification, ingress is counted
from accepted events, and E uses the full sink observed on an accepted D beat.
The checker creates UID and reset-epoch identity from the input plan. A line is
512 bits and each public D data beat is 256 bits, but the field projection,
lowest-free slot choice, half order and queue rules below are characterization
candidates from inputs/docs/grant_buffer.md:22–31, 37–48 and the bound RTL, as
classified in docs/spec/design/grant_buffer.md. They are not confirmed oracle
rules. The minimum standalone Grant path avoids merge, H, multi-beat data and
resource boundaries. Param high bits, broad legal encodings, early-E producer
qualification, parent admission/routing, Probe behavior and threshold equality
remain OPEN in the design and verification specifications.

Expected values are calculated from immutable input intent and accepted-event
history. No DUT pins or runtime model state are used to calculate payloads.
"""

from collections import deque
from dataclasses import dataclass

from suites.cache.l2.testbenches.grant_buffer.transactions import HALF_BITS, H_DEPTH, SLOT_COUNT, WITH_DATA, DFields, MainPipeTask


@dataclass(frozen=True)
class Delivery:
    task: MainPipeTask
    epoch: int
    slot: int | None
    allocation: int
    beats: tuple[DFields, ...]


def project_response(task, slot):
    fields = task.fields
    if fields.opcode in WITH_DATA:
        low = task.line & ((1 << HALF_BITS) - 1)
        high = task.line >> HALF_BITS
        halves = (high, low) if fields.keyword else (low, high)
    else:
        halves = (0,)
    return tuple(
        DFields(
            opcode=int(fields.opcode), param=fields.param, source=fields.source,
            sink=0 if slot is None else slot, denied=task.denied, keyword=fields.keyword,
            data=data, corrupt=bool(task.denied or task.corrupt),
        )
        for data in halves
    )


class GrantBufferModel:
    """Independent ingress order, partial delivery, H debt and address ownership."""

    def __init__(self):
        self.epoch = 0
        self.d_fifo = deque()
        self.held = None
        self.h_fifo = deque()
        self.slots = [None] * SLOT_COUNT
        self._allocation = [0] * SLOT_COUNT
        self._uids = set()

    @property
    def expected_d(self):
        if self.held is not None:
            return self.held, 1
        return (self.d_fifo[0], 0) if self.d_fifo else None

    @property
    def occupancies(self):
        return len(self.d_fifo), sum(item is not None for item in self.slots), len(self.h_fifo)

    def resource_feedback(self, pipes):
        """Common A/C/MSHR verdicts for the isolated leaf, None at ambiguity.

        See P-ADMISSION in inputs/docs/grant_buffer.md and operator_inputs/
        grant-buffer-resource-contract-reconciliation.md. The input history
        supplies qualified s2-s5 stages. No parent s1 activity is assumed.
        """
        d, e, h = self.occupancies
        for stage in pipes:
            if not stage.valid:
                continue
            if stage.channel == 0b001:
                d += 1
                e += 1
                h += 1
            elif stage.channel == 0b100:
                d += 1
            elif stage.channel != 0b010:
                raise ValueError("resource check requires a qualified A, B, or C stage")
            # A qualified CHI snoop (B) returns through CHI and reserves no D/E/H.

        # A shortage wins over another resource's equality in the same OR.
        def verdict(margin):
            return None if margin == 0 else margin > 0

        d_margin = d - SLOT_COUNT
        worst = max(d_margin, e - SLOT_COUNT, h - H_DEPTH)
        # MSHR reserves one entry in each resource.
        return verdict(worst), verdict(d_margin), verdict(worst + 1)

    def plan(self, task):
        """Choose the arrival's slot from prior modeled occupancy."""
        if task is None:
            return None
        if task.uid in self._uids:
            raise ValueError(f"repeated ingress UID {task.uid} in epoch {self.epoch}")
        if task.makes_d and len(self.d_fifo) == SLOT_COUNT:
            raise ValueError("MainPipe arrival needs pre-edge D FIFO space")
        if task.from_local_prefetch and len(self.h_fifo) == H_DEPTH:
            raise ValueError("MainPipe arrival needs pre-edge H FIFO space")
        if not task.tracks_e:
            slot = None
        else:
            slot = next((index for index, entry in enumerate(self.slots) if entry is None), None)
            if slot is None:
                raise ValueError("MainPipe arrival needs pre-edge E slot space")
        generation = self._allocation[slot] + 1 if slot is not None else 0
        return Delivery(task, self.epoch, slot, generation,
                        project_response(task, slot) if task.makes_d else ())

    def commit(self, arrival, *, d_fire, ack_slot, h_fire):
        if d_fire:
            if self.held is not None:
                self.held = None
            else:
                delivery = self.d_fifo.popleft()
                if len(delivery.beats) == 2:
                    self.held = delivery
        if ack_slot is not None:
            self.slots[ack_slot] = None
        if arrival is not None:
            task = arrival.task
            self._uids.add(task.uid)
            if task.makes_d:
                self.d_fifo.append(arrival)
            if task.from_local_prefetch:
                self.h_fifo.append(task.uid)
            if arrival.slot is not None:
                self._allocation[arrival.slot] = arrival.allocation
                self.slots[arrival.slot] = arrival
        if h_fire:
            self.h_fifo.popleft()

    def reset(self):
        old_epoch = self.epoch
        self.__init__()
        self.epoch = old_epoch + 1
