"""Independent input-history ledger and expected-output oracle.

Source of expected values:
* `docs/spec/verification/UnalignQueue.md` sections 2, 4 and 5 (candidate
  contract, `inferred` because document_mode=derive has no startup-captured
  independent specification).
* `docs/spec/design/UnalignQueue.md` sections 2, 3, 4.1 and 4 (inferred).

The model never reads DUT internal `allocated`/`enqPtr`/`deqPtr` signals and
never copies the RTL expressions.  State is kept as an ordered list of accepted
entries plus an accept/consume index pair:

* slot = program-order index mod 2, with tail rollback on cancellation;
* full = two accepted active entries (old occupancy; same-cycle consume does not
  free the slot for a same-cycle accept);
* empty = no active entry (no combinational fromStaS1 -> toDeq bypass);
* redirect cancellation uses the independent half-ring rule
  `distance(entry - cutoff) mod 256 < 128` (equal cutoff cancels);
* reset aborts every old UID and is never counted as a Deq consume;
* a cancelled UID stays in the completion obligation until a later new UID in
  the same physical slot is actually consumed (checked witness).

All per-event accounting is updated only from one immutable DriveStable
snapshot per cycle, in the contract order: head consume, redirect suffix
cancel, accepted unique request append (or reset abort).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from .transactions import (
    AcceptRecord,
    ActiveEntry,
    CancelRecord,
    ConsumeRecord,
    CycleEvents,
    CycleSnapshot,
    ExpectedOutputs,
    IllegalStimulusError,
    OfferRecord,
    RedirectRecord,
    ResetRecord,
    SqPtr,
    output_paddr,
    page_of,
)


@dataclass(slots=True)
class _UidState:
    uid: int
    status: str = "offered"
    lane: Optional[int] = None
    sq: Optional[SqPtr] = None
    page: Optional[int] = None
    input_paddr: Optional[int] = None
    slot: Optional[int] = None
    offered_cycle: Optional[int] = None
    accepted_cycle: Optional[int] = None
    settled_cycle: Optional[int] = None
    cancel_witnessed: bool = False


class UnalignQueueModel:
    """Independent input-history oracle for the two-slot UnalignQueue."""

    def __init__(self) -> None:
        self.queue: list[ActiveEntry] = []
        self.head_index = 0
        self.tail_index = 0
        self.next_seq = 0
        self.records: dict[int, _UidState] = {}
        self.pending_cancel_witness: dict[int, list[int]] = {0: [], 1: []}
        self.accepted_count = 0
        self.consumed_count = 0
        self.cancelled_count = 0
        self.reset_aborted_count = 0
        self.rejected_attempt_count = 0
        self.slot_last_fate: list[Optional[str]] = [None, None]
        self.slot_last_page: list[Optional[int]] = [None, None]
        self.last_reset: Optional[ResetRecord] = None

    # ------------------------------------------------------------------
    # Read-only queries
    # ------------------------------------------------------------------
    @property
    def occupancy(self) -> int:
        return len(self.queue)

    @property
    def active_uids(self) -> tuple[int, ...]:
        return tuple(entry.uid for entry in self.queue)

    def pending_witness_uids(self) -> tuple[int, ...]:
        result: list[int] = []
        for slot in (0, 1):
            result.extend(self.pending_cancel_witness[slot])
        return tuple(result)

    def all_settled(self) -> bool:
        return not self.queue and not self.pending_witness_uids()

    def record_for(self, uid: int) -> Optional[_UidState]:
        return self.records.get(uid)

    def accepted_cycle_for(self, uid: int) -> Optional[int]:
        state = self.records.get(uid)
        return None if state is None else state.accepted_cycle

    def offer_records(self) -> tuple[OfferRecord, ...]:
        return tuple(
            OfferRecord(
                uid=state.uid,
                status=state.status,
                lane=state.lane,
                sq=state.sq,
                page=state.page,
                input_paddr=state.input_paddr,
                slot=state.slot,
                offered_cycle=state.offered_cycle,
                accepted_cycle=state.accepted_cycle,
                settled_cycle=state.settled_cycle,
                cancel_witnessed=state.cancel_witnessed,
            )
            for state in sorted(self.records.values(), key=lambda item: item.uid)
        )

    def obligations(self) -> dict[str, object]:
        return {
            "active_uids": self.active_uids,
            "active_slots": tuple(entry.slot for entry in self.queue),
            "pending_cancel_uids": self.pending_witness_uids(),
            "settled": self.all_settled(),
        }

    # ------------------------------------------------------------------
    # Combinational expected outputs (pre-rising-edge state)
    # ------------------------------------------------------------------
    def expected_outputs(self, snapshot: CycleSnapshot) -> ExpectedOutputs:
        # Asynchronous active-high reset clears allocation/pointers before the
        # reset-cycle sampling point; old payload is not an obligation.
        queue = [] if snapshot.reset else self.queue
        empty = not queue
        full = len(queue) == 2
        gate = (not full) and (not snapshot.redirect_valid)
        ready0 = int(gate and snapshot.lane0.sq == snapshot.addr_ready_ptr)
        ready1 = int(gate and snapshot.lane1.sq == snapshot.addr_ready_ptr)

        deq_valid = int(not empty)
        if not empty:
            head = queue[0]
            deq_paddr: Optional[int] = output_paddr(head.input_paddr)
            deq_sq: Optional[SqPtr] = head.sq
        else:
            deq_paddr = None
            deq_sq = None

        forward_valid: list[int] = [0, 0]
        forward_paddr: list[Optional[int]] = [None, None]
        forward_sq: list[Optional[SqPtr]] = [None, None]
        for entry in queue:
            if entry.slot in (0, 1):
                forward_valid[entry.slot] = 1
                forward_paddr[entry.slot] = output_paddr(entry.input_paddr)
                forward_sq[entry.slot] = entry.sq

        return ExpectedOutputs(
            fromStaS1_0_ready=ready0,
            fromStaS1_1_ready=ready1,
            toDeqModule_valid=deq_valid,
            toDeqModule_paddr=deq_paddr,
            toDeqModule_sq=deq_sq,
            forwardValid_0=forward_valid[0],
            forwardValid_1=forward_valid[1],
            forwardEntries_0_paddr=forward_paddr[0],
            forwardEntries_0_sq=forward_sq[0],
            forwardEntries_1_paddr=forward_paddr[1],
            forwardEntries_1_sq=forward_sq[1],
        )

    # ------------------------------------------------------------------
    # Ledger update for one snapshot (contract edge order)
    # ------------------------------------------------------------------
    def _note_offers(self, snapshot: CycleSnapshot, cycle: int) -> None:
        for index, lane in ((0, snapshot.lane0), (1, snapshot.lane1)):
            if not lane.valid:
                continue
            if lane.uid is None:
                raise IllegalStimulusError(
                    f"fromStaS1[{index}] valid cycle {cycle} has no producer UID"
                )
            state = self.records.get(lane.uid)
            if state is None:
                self.records[lane.uid] = _UidState(
                    uid=lane.uid,
                    status="offered",
                    offered_cycle=cycle,
                )
            elif state.offered_cycle is None:
                state.offered_cycle = cycle

    def apply(self, snapshot: CycleSnapshot, cycle: int) -> CycleEvents:
        occupancy_before = len(self.queue)

        if snapshot.reset:
            aborted = tuple(entry.uid for entry in self.queue)
            for entry in self.queue:
                state = self.records[entry.uid]
                state.status = "reset_aborted"
                state.settled_cycle = cycle
            self.reset_aborted_count += len(aborted)
            self.queue.clear()
            self.head_index = 0
            self.tail_index = 0
            self.slot_last_fate = [None, None]
            record = ResetRecord(
                cycle=cycle,
                aborted_uids=aborted,
                occupancy_before=occupancy_before,
            )
            self.last_reset = record
            return CycleEvents(
                cycle=cycle,
                occupancy_before=occupancy_before,
                occupancy_after=0,
                reset_aborted=aborted,
                reset=record,
            )

        self._note_offers(snapshot, cycle)

        expected = self.expected_outputs(snapshot)
        ready = (expected.fromStaS1_0_ready, expected.fromStaS1_1_ready)

        fired: list[int] = []
        rejected: list[tuple[int, int]] = []
        for index, lane in ((0, snapshot.lane0), (1, snapshot.lane1)):
            if not lane.valid:
                continue
            if ready[index]:
                fired.append(index)
            else:
                rejected.append((lane.uid if lane.uid is not None else -1, index))
        if len(fired) > 1:
            raise IllegalStimulusError(
                f"cycle {cycle}: both fromStaS1 lanes would be accepted "
                "(outside the legal one-hot acceptance domain)"
            )
        if rejected:
            self.rejected_attempt_count += len(rejected)

        # Pre-edge view determines consumption, redirect suffix and legality.
        pre_queue = list(self.queue)
        consumed_entry: Optional[ActiveEntry] = None
        if pre_queue and snapshot.deq_ready:
            consumed_entry = pre_queue[0]

        cancel_entries: list[ActiveEntry] = []
        redirect_record: Optional[RedirectRecord] = None
        if snapshot.redirect_valid:
            matching = [
                entry
                for entry in pre_queue
                if entry.sq.is_not_before(snapshot.redirect_sq)
            ]
            committed_count = (
                (1 if pre_queue else 0)
                if snapshot.committed_prefix is None
                else max(0, min(int(snapshot.committed_prefix), len(pre_queue)))
            )
            if matching:
                first_index = pre_queue.index(matching[0])
                if first_index < committed_count:
                    raise IllegalStimulusError(
                        f"cycle {cycle}: redirect cutoff cancels the committed "
                        "head or a committed-prefix entry; outside the legal domain"
                    )
                if first_index == 0 and pre_queue and snapshot.deq_ready:
                    raise IllegalStimulusError(
                        f"cycle {cycle}: redirect cutoff cancels the head being "
                        "consumed in the same cycle; outside the legal domain"
                    )
            if matching:
                first_index = pre_queue.index(matching[0])
                if matching != pre_queue[first_index:]:
                    raise IllegalStimulusError(
                        f"cycle {cycle}: redirect cancellation set is not a "
                        "younger suffix of the accepted order"
                    )
                cancel_entries = matching
            redirect_record = RedirectRecord(
                cycle=cycle,
                cutoff=snapshot.redirect_sq,
                cancel_uids=tuple(entry.uid for entry in cancel_entries),
                consumed_uids=(
                    (consumed_entry.uid,) if consumed_entry is not None else ()
                ),
                ready0=ready[0],
                ready1=ready[1],
            )

        consumed_records: list[ConsumeRecord] = []

        # 1) Actual head consumption (valid && ready on pre-edge snapshot).
        if consumed_entry is not None:
            head = self.queue.pop(0)
            if head.uid != consumed_entry.uid:
                raise AssertionError("internal ledger queue corruption")
            self.head_index += 1
            state = self.records[head.uid]
            state.status = "consumed"
            state.settled_cycle = cycle
            self.consumed_count += 1
            self.slot_last_fate[head.slot] = "consumed"
            self.slot_last_page[head.slot] = head.page
            pending = self.pending_cancel_witness.get(head.slot, [])
            if pending:
                for cancel_uid in pending:
                    self.records[cancel_uid].cancel_witnessed = True
                pending.clear()
            consumed_records.append(
                ConsumeRecord(
                    cycle=cycle,
                    uid=head.uid,
                    slot=head.slot,
                    sq=head.sq,
                    paddr=output_paddr(head.input_paddr),
                    input_paddr=head.input_paddr,
                    observed_paddr=snapshot.toDeqModule_paddr,
                    observed_sq=snapshot.toDeqModule_sq,
                )
            )

        # 2) Redirect cancellation of the accepted-order younger suffix.
        cancel_records: list[CancelRecord] = []
        if snapshot.redirect_valid and cancel_entries:
            count = len(cancel_entries)
            if tuple(self.queue[-count:]) != tuple(cancel_entries):
                raise IllegalStimulusError(
                    f"cycle {cycle}: redirect cancellation is not the current tail"
                )
            cancelled = self.queue[-count:]
            del self.queue[-count:]
            self.tail_index -= count
            self.cancelled_count += count
            for entry in cancelled:
                state = self.records[entry.uid]
                state.status = "cancelled"
                state.settled_cycle = cycle
                state.cancel_witnessed = False
                self.pending_cancel_witness[entry.slot].append(entry.uid)
                self.slot_last_fate[entry.slot] = "cancelled"
                self.slot_last_page[entry.slot] = entry.page
                cancel_records.append(
                    CancelRecord(
                        cycle=cycle,
                        uid=entry.uid,
                        slot=entry.slot,
                        sq=entry.sq,
                    )
                )

        # 3) Actual unique accepted request appended at the tail slot.
        accept_records: list[AcceptRecord] = []
        if fired:
            index = fired[0]
            lane = snapshot.lane0 if index == 0 else snapshot.lane1
            uid = lane.uid
            if uid is None:
                raise IllegalStimulusError(
                    f"cycle {cycle}: accepted lane {index} has no producer UID"
                )
            state = self.records.get(uid)
            if state is None:
                state = _UidState(uid=uid, offered_cycle=cycle)
                self.records[uid] = state
            if state.accepted_cycle is not None:
                raise IllegalStimulusError(
                    f"cycle {cycle}: UID {uid} accepted more than once"
                )
            if state.status not in ("offered", "rejected"):
                raise IllegalStimulusError(
                    f"cycle {cycle}: UID {uid} reused after terminal status "
                    f"{state.status!r}"
                )
            for active in self.queue:
                if active.sq == lane.sq:
                    raise IllegalStimulusError(
                        f"cycle {cycle}: request SQ {lane.sq} duplicates an "
                        "already active SQ (outside legal producer domain)"
                    )
            slot = self.tail_index % 2
            prev_fate = self.slot_last_fate[slot]
            prev_page = self.slot_last_page[slot]
            entry = ActiveEntry(
                uid=uid,
                seq=self.next_seq,
                slot=slot,
                sq=lane.sq,
                page=page_of(lane.paddr),
                input_paddr=lane.paddr,
                accepted_cycle=cycle,
            )
            self.queue.append(entry)
            self.tail_index += 1
            self.next_seq += 1
            self.accepted_count += 1
            state.status = "active"
            state.lane = index
            state.sq = lane.sq
            state.page = entry.page
            state.input_paddr = lane.paddr
            state.slot = slot
            state.accepted_cycle = cycle
            self.slot_last_fate[slot] = "active"
            self.slot_last_page[slot] = entry.page
            accept_records.append(
                AcceptRecord(
                    uid=uid,
                    cycle=cycle,
                    lane=index,
                    slot=slot,
                    sq=lane.sq,
                    page=entry.page,
                    input_paddr=lane.paddr,
                    prev_slot_fate=prev_fate,
                    prev_slot_page=prev_page,
                )
            )

        if len(self.queue) > 2:
            raise AssertionError("internal capacity accounting exceeded two slots")
        if self.tail_index - self.head_index != len(self.queue):
            raise AssertionError("internal pointer/queue accounting mismatch")

        return CycleEvents(
            cycle=cycle,
            occupancy_before=occupancy_before,
            occupancy_after=len(self.queue),
            accepted=tuple(accept_records),
            consumed=tuple(consumed_records),
            cancelled=tuple(cancel_records),
            reset_aborted=(),
            redirect=redirect_record,
            reset=None,
            rejected_lanes=tuple(rejected),
        )
