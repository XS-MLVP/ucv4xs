"""Candidate reference model for SnoopUnit (O-HIST/O-BUF-RR/O-DEP/O-RESET).

Source status and applicability
-------------------------------
* This model targets the fixed ``DefaultConfig`` closure recorded by
  ``baseline.json`` for public main commit
  ``9b0eeb0a578200b0cff50e0f03f10d459adef1ab``. The closure fingerprints are
  ``SnoopUnit.sv`` ``cbe45dd5ccf562a97f5dac36baced327debfc0c5559f739c414dd0a122d5b68d``
  and ``FastArbiter_119.sv``
  ``9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f``.
* In ``derive`` mode no independently supplied interface or microarchitecture
  document exists. The rules below are therefore an ``inferred``
  characterization of the current RTL plus
  ``docs/spec/{design,verification}/snoop_unit.md``, not a ``confirmed``
  independent contract. Expected values are never read or fitted from DUT
  actual outputs.
* ``SnoopUnit`` has no module parameters: 16 buffer slots, set[12:0],
  bank[1:0], tag[26:0], txnID[11:0], chiOpcode[6:0], one exported snpVec bit,
  async active-high ``reset`` and one rising ``clock`` edge per frame.
* Dependency match requires ``io_in_bits_replSnp=1`` AND a valid ``respInfo``
  slot with equal ``{tag, set}``, opcode in {0x26, 0x07, 0x0C} and
  ``w_compack=0``.  Ack unlock requires ``io_ack_valid=1``, opcode 0x02 and
  ``txnID == waitID``.
* For this configuration the visible constants are ``fwdNID=0``,
  ``fwdTxnID=0`` and ``doNotGoToSD=1`` for every valid bypass or buffered
  item.  ``replSnp`` has no output port (OBS-REPL), so it is kept in the model
  payload but cannot be compared at ``io_out``.

Identity, units and granularity
-------------------------------
* Identity is assigned on the input side: every ``io_in_valid=1`` offer gets a
  fresh ``uid`` (``next_uid``) and keeps its full ``Request`` payload; slots,
  ``wait_id`` and the per-UID ledger refer back to that offer identity.  An
  output handshake maps back through the owning slot's ``uid``.
* One ``process_cycle`` call models exactly one clock cycle at the rising edge:
  the combinational ``io_out`` vector is predicted from pre-edge state and this
  frame's inputs, then state commits once at the edge.  A fire is counted only
  when ``io_out_valid & io_out_ready`` is true in that frame.
* Round-robin selection follows the current FastArbiter control equations
  (``FastArbiter_119.sv:580-901,925-1322``): the lowest set bit of
  ``rrGrantMask & pendingMask`` wins when that bit is still valid, otherwise
  the lowest valid slot wins; ``pendingMask = valids & ~chosenOH`` and
  ``rrGrantMask`` (bits strictly above the granted index) update only on a
  grant (``io_out_ready & |valids``).

State semantics
---------------
* ``slots[i]``: ``valid`` marks occupancy, ``ready`` marks dependency-resolved
  (``ready = ~dep_match`` on write; an ack sets it for the lowest matching
  waiter), ``uid/payload`` are the accepted request, ``wait_id`` is the
  lowest-index matching respInfo ``reqID`` (or respInfo[15] when unmatched),
  and ``do_not_go_to_sd`` is set to 1 on write and sticky until reset.
* Allocation uses pre-edge ``valid``: lowest free slot, only when the buffer is
  not full and the request is not a same-cycle bypass handshake.  A slot
  released in the same cycle is therefore not reused.
* ``pending_mask``/``rr_grant_mask`` are the arbiter's round-robin memory; both
  clear on reset and update only on grant.
* ``stalled_uid`` records the candidate horizontal-hold obligation while
  ``io_out_valid=1`` and ``io_out_ready=0``. This is deliberately separate
  from the current RTL's combinational selection and preserves the historical
  ``BUG-001-CASE-004`` distinguishing sample. If the RTL preempts a stalled
  payload with a lower-index newcomer, the full-vector comparison reports a
  real failure; expected values are never relaxed to match actual output.
* ``ack_unlock_index`` uses pre-edge waiting state, so a newly written slot is
  not unlocked by an ack in its write cycle. A slot released in a grant cycle
  is likewise unavailable to the same-cycle allocator.

Known-answer and distinguishing samples (exercised by model self-tests)
-------------------------------------------------------------------------
* RR order with slots {0,1,2} ready -> 0,1,2 (rejects a highest-index or
  fixed-priority rule).
* RR pendingMask sample: slots {0,2} ready, grant 0, slot 1 becomes ready ->
  the next grant is 2 (pendingMask lacks 1) and then 1 after wrap; a
  "lowest valid always" rule would pick 1 before 2.
* Match positive: replSnp=1 and respInfo[5] valid/set/tag/opcode=0x26/
  w_compack=0 -> dep_match, waitID=respInfo[5].reqID, no bypass until a
  matching ack.
* Match negatives (one changed condition each): replSnp=0, valid=0, tag!=,
  set!=, opcode=0x01, w_compack=1 -> no dependency, same-cycle bypass.
* Multi-match: respInfo[2] and [5] both match with different reqIDs -> waitID
  is slot 2's reqID; an ack for slot 5's reqID must not unlock.
* Ack one-per-cycle: two waiting slots share waitID -> the first ack unlocks
  only the lower index; the second ack unlocks the other.
* Same-cycle write+ack: a newly written matching slot is not unlocked by an
  ack in its write cycle (update_vec uses pre-edge valid).
* Backpressure hold: ready slot 5 stalled with out_ready=0; a lower-index slot
  becoming ready must not change the presented payload (spec hold vs RTL
  fallback).
* Full buffer: 16 ready slots + 17th request -> dropped (FC-BUFFER-FULL open);
  16 waiting slots + non-matching request -> bypass handshake.
* Concurrency: ready slot 0 issued while a new request is allocated -> the new
  item takes the lowest free pre-edge slot, not the slot released this cycle.
* Reset: ready+waiting entries cancelled, masks cleared, no residual output;
  reset does not gate combinational bypass (FC-RESET inferred).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .transactions import (
    CycleFrame,
    CyclePrediction,
    HandshakeEvent,
    LedgerEntry,
    LedgerSummary,
    OutputSnapshot,
    Request,
)


MATCH_OPCODES = (0x26, 0x07, 0x0C)
ACK_OPCODE = 0x02
SLOT_COUNT = 16


@dataclass
class BufferSlot:
    """One specification-level buffer slot, independent of DUT internals."""

    valid: bool = False
    ready: bool = False
    uid: int | None = None
    payload: Request = field(default_factory=Request)
    wait_id: int = 0
    do_not_go_to_sd: int = 0


def _lowest_set_index(mask: int) -> int | None:
    if mask == 0:
        return None
    return (mask & -mask).bit_length() - 1


def _upper_grant_mask(index: int) -> int:
    """Mask bits strictly above ``index`` (matching the staged RR update)."""
    if index >= SLOT_COUNT - 1:
        return 0
    return ((1 << SLOT_COUNT) - 1) & ~((1 << (index + 1)) - 1)


class ReferenceModel:
    """Independent stateful SnoopUnit model built from the verification spec."""

    def __init__(self) -> None:
        self.slots: list[BufferSlot] = [BufferSlot() for _ in range(SLOT_COUNT)]
        self.pending_mask: int = 0
        self.rr_grant_mask: int = 0
        self.next_uid: int = 0
        self.entries: dict[int, LedgerEntry] = {}
        self.stalled_uid: int | None = None
        self.previous_out_ready: int | None = None
        self.previous_buffer_stall: bool = False
        self.previous_release_index: int | None = None

    def reset_state(self, cycle_index: int | None = None) -> tuple[int, ...]:
        """Apply asynchronous reset immediately and cancel accepted items."""
        cancelled: list[int] = []
        for entry in self.entries.values():
            if entry.outstanding:
                entry.cancelled_cycle = cycle_index
                cancelled.append(entry.uid)
        self.slots = [BufferSlot() for _ in range(SLOT_COUNT)]
        self.pending_mask = 0
        self.rr_grant_mask = 0
        self.stalled_uid = None
        self.previous_buffer_stall = False
        self.previous_release_index = None
        return tuple(cancelled)

    def _match_indices(self, frame: CycleFrame) -> tuple[int, ...]:
        request = frame.request
        if not request.repl_snp:
            return ()
        matches: list[int] = []
        for index, table_entry in enumerate(frame.resp_info):
            if (
                table_entry.valid
                and table_entry.set == request.set
                and table_entry.tag == request.tag
                and table_entry.opcode in MATCH_OPCODES
                and not table_entry.w_compack
            ):
                matches.append(index)
        return tuple(matches)

    def _choose_slot(self, valid_mask: int) -> int | None:
        if valid_mask == 0:
            return None
        candidate = self.rr_grant_mask & self.pending_mask
        if candidate:
            preferred = _lowest_set_index(candidate)
            if preferred is not None and (valid_mask >> preferred) & 1:
                return preferred
        return _lowest_set_index(valid_mask)

    def _slot_for_uid(self, uid: int | None) -> int | None:
        if uid is None:
            return None
        for index, slot in enumerate(self.slots):
            if slot.valid and slot.ready and slot.uid == uid:
                return index
        return None

    @staticmethod
    def _output_all_zero() -> OutputSnapshot:
        return OutputSnapshot(
            valid=0,
            set=0,
            bank=0,
            tag=0,
            snp_vec_0=0,
            txn_id=0,
            fwd_nid=0,
            fwd_txn_id=0,
            chi_opcode=0,
            ret_to_src=0,
            do_not_go_to_sd=0,
        )

    def process_cycle(self, frame: CycleFrame, cycle_index: int) -> CyclePrediction:
        """Predict combinational outputs, update ledger and commit the edge."""
        previous_out_ready = self.previous_out_ready
        previous_buffer_stall = self.previous_buffer_stall
        previous_release_index = self.previous_release_index

        cancelled: tuple[int, ...] = ()
        if frame.reset:
            cancelled = self.reset_state(cycle_index)

        occupancy_before = sum(1 for slot in self.slots if slot.valid)
        ready_count = sum(1 for slot in self.slots if slot.valid and slot.ready)
        valids_mask = sum(
            1 << index
            for index, slot in enumerate(self.slots)
            if slot.valid and slot.ready
        )
        arb_valid = valids_mask != 0
        chosen_index = self._choose_slot(valids_mask)
        hold_index = self._slot_for_uid(self.stalled_uid)
        if hold_index is not None:
            chosen_index = hold_index

        matches = self._match_indices(frame)
        dep_match = bool(matches)
        wait_id = frame.resp_info[matches[0]].req_id if matches else frame.resp_info[15].req_id
        can_flow = (not dep_match) and (not arb_valid)
        io_out_valid = int(bool(frame.valid and can_flow) or arb_valid)

        offer_uid = self.next_uid if frame.valid else None
        if frame.valid:
            self.next_uid += 1

        if io_out_valid and frame.valid and can_flow:
            output_source = "bypass"
            output_uid = offer_uid
            output = OutputSnapshot(
                valid=1,
                set=frame.request.set,
                bank=frame.request.bank,
                tag=frame.request.tag,
                snp_vec_0=frame.request.snp_vec_0,
                txn_id=frame.request.txn_id,
                fwd_nid=0,
                fwd_txn_id=0,
                chi_opcode=frame.request.chi_opcode,
                ret_to_src=frame.request.ret_to_src,
                do_not_go_to_sd=1,
            )
        elif io_out_valid and arb_valid and chosen_index is not None:
            output_source = "buffer"
            slot = self.slots[chosen_index]
            output_uid = slot.uid
            payload = slot.payload
            output = OutputSnapshot(
                valid=1,
                set=payload.set,
                bank=payload.bank,
                tag=payload.tag,
                snp_vec_0=payload.snp_vec_0,
                txn_id=payload.txn_id,
                fwd_nid=0,
                fwd_txn_id=0,
                chi_opcode=payload.chi_opcode,
                ret_to_src=payload.ret_to_src,
                do_not_go_to_sd=slot.do_not_go_to_sd,
            )
        else:
            output_source = None
            output_uid = None
            output = self._output_all_zero()
            if can_flow:
                output = OutputSnapshot(
                    valid=0,
                    set=frame.request.set,
                    bank=frame.request.bank,
                    tag=frame.request.tag,
                    snp_vec_0=frame.request.snp_vec_0,
                    txn_id=frame.request.txn_id,
                    fwd_nid=0,
                    fwd_txn_id=0,
                    chi_opcode=frame.request.chi_opcode,
                    ret_to_src=frame.request.ret_to_src,
                    do_not_go_to_sd=1,
                )

        alloc = (
            occupancy_before < SLOT_COUNT
            and bool(frame.valid)
            and not (can_flow and bool(frame.out_ready))
            and not frame.reset
        )
        insert_index = next(
            (index for index, slot in enumerate(self.slots) if not slot.valid),
            None,
        )
        if not alloc:
            insert_index = None

        bypass_handshake = bool(frame.valid and can_flow and frame.out_ready)
        arb_grant = bool(arb_valid and frame.out_ready)
        release_index = chosen_index if arb_grant else None

        ack_waiter_count = sum(
            1 for slot in self.slots if slot.valid and not slot.ready
        )
        ack_unlock_index: int | None = None
        ack_matching_waiters = 0
        if frame.ack.valid and frame.ack.opcode == ACK_OPCODE:
            matching = [
                index
                for index, slot in enumerate(self.slots)
                if slot.valid and not slot.ready and slot.wait_id == frame.ack.txn_id
            ]
            ack_matching_waiters = len(matching)
            if matching:
                ack_unlock_index = matching[0]

        event: HandshakeEvent | None = None
        if io_out_valid and frame.out_ready:
            if output_source == "bypass":
                event = HandshakeEvent(
                    cycle_index=cycle_index,
                    uid=offer_uid,
                    source="bypass",
                    payload=frame.request,
                    slot_index=None,
                    accepted_cycle=cycle_index,
                )
            elif output_source == "buffer" and chosen_index is not None:
                slot = self.slots[chosen_index]
                accepted_cycle = None
                if slot.uid is not None and slot.uid in self.entries:
                    accepted_cycle = self.entries[slot.uid].accepted_cycle
                event = HandshakeEvent(
                    cycle_index=cycle_index,
                    uid=slot.uid,
                    source="buffer",
                    payload=slot.payload,
                    slot_index=chosen_index,
                    accepted_cycle=accepted_cycle,
                )

        if frame.reset:
            if event is not None and event.source == "bypass":
                self._record_bypass(offer_uid, frame.request, cycle_index)
            elif offer_uid is not None:
                self._record_unaccepted(offer_uid, frame.request, cycle_index)
            self.stalled_uid = None
            self.previous_buffer_stall = False
            self.previous_release_index = None
        else:
            if event is not None and event.source == "buffer" and event.uid is not None:
                entry = self.entries.get(event.uid)
                if entry is not None:
                    entry.completed_cycle = cycle_index
            if ack_unlock_index is not None:
                slot = self.slots[ack_unlock_index]
                slot.ready = True
                if slot.uid is not None and slot.uid in self.entries:
                    self.entries[slot.uid].unlocked_cycle = cycle_index
            if arb_grant and chosen_index is not None:
                self.slots[chosen_index].valid = False
                self.slots[chosen_index].ready = False
            if alloc and insert_index is not None and offer_uid is not None:
                self.slots[insert_index] = BufferSlot(
                    valid=True,
                    ready=not dep_match,
                    uid=offer_uid,
                    payload=frame.request,
                    wait_id=wait_id,
                    do_not_go_to_sd=1,
                )
                self.entries[offer_uid] = LedgerEntry(
                    uid=offer_uid,
                    payload=frame.request,
                    offered_cycle=cycle_index,
                    accepted_cycle=cycle_index,
                    source="buffer",
                    wait_id=wait_id,
                )
            elif bypass_handshake and offer_uid is not None:
                self._record_bypass(offer_uid, frame.request, cycle_index)
            elif offer_uid is not None:
                self._record_unaccepted(offer_uid, frame.request, cycle_index)

            if arb_grant and chosen_index is not None:
                self.pending_mask = valids_mask & ~(1 << chosen_index)
                self.rr_grant_mask = _upper_grant_mask(chosen_index)
            self.previous_release_index = release_index
            self.previous_buffer_stall = bool(
                io_out_valid and not frame.out_ready and output_source == "buffer"
            )
            self.stalled_uid = (
                output_uid if io_out_valid and not frame.out_ready else None
            )

        self.previous_out_ready = frame.out_ready
        return CyclePrediction(
            cycle_index=cycle_index,
            frame=frame,
            output=output,
            dep_match=dep_match,
            match_indices=matches,
            wait_id=wait_id,
            can_flow=can_flow,
            arb_valid=arb_valid,
            chosen_index=chosen_index,
            occupancy_before=occupancy_before,
            ready_count=ready_count,
            alloc=alloc,
            insert_index=insert_index,
            bypass_handshake=bypass_handshake,
            arb_grant=arb_grant,
            release_index=release_index,
            ack_unlock_index=ack_unlock_index,
            ack_waiter_count=ack_waiter_count,
            offer_uid=offer_uid,
            output_uid=output_uid,
            output_source=output_source,
            stalled_uid=self.stalled_uid,
            event=event,
            reset_asserted=bool(frame.reset),
            cancelled_uids=cancelled,
            ack_matching_waiters=ack_matching_waiters,
            previous_out_ready=previous_out_ready,
            previous_buffer_stall=previous_buffer_stall,
            previous_release_index=previous_release_index,
        )

    def _record_bypass(self, uid: int | None, payload: Request, cycle_index: int) -> None:
        if uid is None:
            return
        self.entries[uid] = LedgerEntry(
            uid=uid,
            payload=payload,
            offered_cycle=cycle_index,
            accepted_cycle=cycle_index,
            completed_cycle=cycle_index,
            source="bypass",
        )

    def _record_unaccepted(self, uid: int, payload: Request, cycle_index: int) -> None:
        self.entries[uid] = LedgerEntry(
            uid=uid,
            payload=payload,
            offered_cycle=cycle_index,
        )

    def has_outstanding(self) -> bool:
        return any(entry.outstanding for entry in self.entries.values())

    def ledger_summary(self) -> LedgerSummary:
        entries = list(self.entries.values())
        outstanding = [entry.uid for entry in entries if entry.outstanding]
        return LedgerSummary(
            offered=len(entries),
            accepted=sum(entry.accepted_cycle is not None for entry in entries),
            completed=sum(entry.completed_cycle is not None for entry in entries),
            cancelled=sum(entry.cancelled_cycle is not None for entry in entries),
            unaccepted=sum(
                entry.accepted_cycle is None and entry.cancelled_cycle is None
                for entry in entries
            ),
            outstanding=len(outstanding),
            outstanding_uids=tuple(sorted(outstanding)),
        )

    def waiting_uids(self) -> tuple[int, ...]:
        """Return UIDs currently accepted and waiting for a dependency ack."""
        waiting = [
            slot.uid
            for slot in self.slots
            if slot.valid and not slot.ready and slot.uid is not None
        ]
        return tuple(waiting)
