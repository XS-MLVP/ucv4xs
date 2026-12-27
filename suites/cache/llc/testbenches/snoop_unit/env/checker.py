"""Candidate cycle comparator, per-UID ledger and coverage classification.

Source status and applicability: this checker targets the public-main
``9b0eeb0a578200b0cff50e0f03f10d459adef1ab`` / ``DefaultConfig`` closure in
``baseline.json``. Under ``derive`` mode its comparison rules are an
``inferred`` characterization of the current specification and RTL, not a
``confirmed`` independent contract. Open boundaries (unexported ``replSnp``,
full-buffer behavior, and reset-time bypass) remain open/inferred and are not
promoted to confirmed pass by a model self-check.

One ``observe`` call covers one SnoopUnit clock cycle (pre-edge snapshot);
identity is the offer ``uid`` from ``ReferenceModel``; the compared output
vector has 11 fields (``valid`` plus 10 payload/constant fields) at the
specification widths in ``OUTPUT_WIDTHS``.

The comparator consumes only the immutable ``CycleSnapshot`` (all-channel
pre-edge sample) and the ``CyclePrediction`` produced by the candidate
``ReferenceModel`` (which itself sees only the external input frame). It never
reads DUT internals and never builds expected values from actual outputs.
Every cycle is compared on the full visible output vector through Toffee's
``Scoreboard`` before the clock edge commits; the payload is compared even
when ``valid=0`` because the design spec pins the canFlow/issueArb mux for
every cycle.  The per-UID ledger records offered/accepted/completed/cancelled/
unaccepted/outstanding obligations and rejects completions for unaccepted,
cancelled or duplicate UIDs.  ``build_coverage_snapshot`` may classify actual
observations into coverage bins but never feeds them back into expected values.
"""

from __future__ import annotations

from toffee import Scoreboard

from .oracle import ACK_OPCODE, MATCH_OPCODES
from .transactions import (
    Ack,
    CyclePrediction,
    CycleSnapshot,
    HandshakeEvent,
    LedgerEntry,
    LedgerSummary,
    OutputSnapshot,
    Request,
    SnoopUnitEnvironmentError,
    request_from_output,
)


def compare_output_snapshot(
    cycle_index: int, expected: OutputSnapshot, actual: OutputSnapshot
) -> None:
    """Compare the complete visible output vector through Toffee's Scoreboard."""
    Scoreboard(f"snoop_unit.cycle[{cycle_index}]").check(
        expected=expected, actual=actual
    )


def _match_outcome(prediction: CyclePrediction, frame) -> str:
    opcode_names = {"match_0x26": 0x26, "match_0x07": 0x07, "match_0x0c": 0x0C}
    if prediction.dep_match:
        opcodes = {frame.resp_info[index].opcode for index in prediction.match_indices}
        if len(opcodes) == 1:
            opcode = next(iter(opcodes))
            for name, value in opcode_names.items():
                if opcode == value:
                    return name
        return "unclassified"

    reasons: set[str] = set()
    request = frame.request
    for entry in frame.resp_info:
        checks = (
            ("nomatch_replsnp0", bool(request.repl_snp)),
            ("nomatch_slot_invalid", bool(entry.valid)),
            ("nomatch_tag", entry.tag == request.tag),
            ("nomatch_set", entry.set == request.set),
            ("nomatch_opcode", entry.opcode in MATCH_OPCODES),
            ("nomatch_wcompack", not entry.w_compack),
        )
        failures = [name for name, passed in checks if not passed]
        if len(failures) == 1:
            reasons.add(failures[0])
    return reasons.pop() if len(reasons) == 1 else "unclassified"


def build_coverage_snapshot(
    snapshot: CycleSnapshot, prediction: CyclePrediction
) -> dict[str, object]:
    """Classify one cycle from the shared snapshot and independent model."""
    frame = snapshot.frame
    actual = snapshot.outputs
    valid = frame.valid
    out_ready = frame.out_ready
    actual_valid = actual.valid
    dep_match = prediction.dep_match
    matches = prediction.match_indices
    can_flow = prediction.can_flow
    ready_count = prediction.ready_count
    occupancy = prediction.occupancy_before
    alloc = prediction.alloc
    bypass_hs = prediction.bypass_handshake

    if not valid:
        bypass_route = "idle"
    elif can_flow:
        bypass_route = (
            "bypass_handshake" if out_ready else "bypass_backpressure_buffered"
        )
    elif ready_count > 0:
        bypass_route = "blocked_by_ready"
    else:
        bypass_route = "blocked_by_dependency"

    if valid:
        if alloc and dep_match:
            alloc_action = "waiting_write"
        elif alloc and prediction.previous_release_index is not None:
            alloc_action = "accept_after_release"
        elif alloc and occupancy == 0:
            alloc_action = "accept_empty_slot"
        elif alloc:
            alloc_action = "accept_partial"
        else:
            alloc_action = "unclassified"
    else:
        alloc_action = "unclassified"

    if actual_valid and out_ready:
        valid_ready = "valid_ready1"
    elif actual_valid:
        valid_ready = "valid_ready0"
    elif out_ready:
        valid_ready = "idle_ready1"
    else:
        valid_ready = "idle_ready0"

    expected_source = prediction.output_source
    output_matches = actual == prediction.output
    source_credit = (
        expected_source
        if actual_valid
        and output_matches
        and expected_source in ("bypass", "buffer")
        else "unclassified"
    )

    if source_credit == "buffer" and not out_ready:
        stall_phase = (
            "stall_continued" if prediction.previous_buffer_stall else "stall_first"
        )
    else:
        stall_phase = "unclassified"

    if actual_valid and prediction.previous_out_ready is not None:
        if prediction.previous_out_ready == 0 and out_ready == 1:
            ready_transition = "resume_0_to_1"
        elif prediction.previous_out_ready == 1 and out_ready == 0:
            ready_transition = "enter_stall_1_to_0"
        else:
            ready_transition = "unclassified"
    else:
        ready_transition = "unclassified"

    if occupancy == 0:
        full_state = "empty"
    elif occupancy >= 16 and ready_count == 0:
        full_state = "full_all_waiting"
    elif occupancy >= 16:
        full_state = "full_with_ready"
    else:
        full_state = "partial"

    if (
        full_state == "full_all_waiting"
        and can_flow
        and valid
        and out_ready
        and actual_valid
    ):
        full_bypass_accept = "bypass_when_full_waiting"
    else:
        full_bypass_accept = "unclassified"

    if occupancy >= 16 and valid and ready_count > 0 and not alloc:
        if out_ready:
            full_overflow_diag = "samecycle_release_reject"
        else:
            full_overflow_diag = "drop_17th_ready_exists"
    else:
        full_overflow_diag = "unclassified"

    issue_fire = bool(actual_valid and out_ready)
    if issue_fire and alloc:
        concurrent_event = "issue_and_alloc"
    elif issue_fire:
        concurrent_event = "issue_only"
    elif alloc:
        concurrent_event = "alloc_only"
    else:
        concurrent_event = "neither"

    concurrent_new_item = (
        "deferred_to_later"
        if concurrent_event == "issue_and_alloc" and not bypass_hs
        else "unclassified"
    )

    if not valid:
        dep_outcome = "unclassified"
    else:
        dep_outcome = _match_outcome(prediction, frame)

    if len(matches) == 1:
        dep_multi = "single_match"
    elif len(matches) > 1:
        dep_multi = "multiple_match"
    else:
        dep_multi = "unclassified"

    ack: Ack = frame.ack
    if not ack.valid:
        ack_class = "no_ack"
    elif ack.opcode != ACK_OPCODE:
        ack_class = "opcode_mismatch"
    elif prediction.ack_matching_waiters >= 2:
        ack_class = "unlock_multi_lowest"
    elif prediction.ack_matching_waiters == 1:
        ack_class = "unlock_single"
    elif alloc and dep_match and prediction.wait_id == ack.txn_id:
        ack_class = "samecycle_new_write_only"
    else:
        ack_class = "txnid_mismatch"

    handshake = bool(actual_valid and out_ready)
    if handshake:
        const_ok = (
            actual.fwd_nid == 0
            and actual.fwd_txn_id == 0
            and actual.do_not_go_to_sd == 1
        )
        out_const_fields = "zero_fwd_one_dnsd" if const_ok else "unclassified"
        if actual.fwd_nid != 0 or actual.fwd_txn_id != 0:
            out_const_violation = "fwd_nonzero"
        elif actual.do_not_go_to_sd != 1:
            out_const_violation = "dnsd_zero"
        else:
            out_const_violation = "unclassified"
    else:
        out_const_fields = "unclassified"
        out_const_violation = "unclassified"

    if frame.reset:
        reset_phase = "in_reset"
    elif occupancy == 0:
        reset_phase = "post_reset_empty"
    else:
        reset_phase = "post_reset_active"

    if reset_phase == "post_reset_empty":
        if can_flow and valid and out_ready and actual_valid:
            post_reset_outcome = "bypass_handshake"
        elif alloc:
            post_reset_outcome = "buffer_accepted"
        else:
            post_reset_outcome = "unclassified"
    else:
        post_reset_outcome = "unclassified"

    if prediction.cancelled_uids:
        reset_diag = "inflight_cancel"
    elif frame.reset and actual_valid:
        reset_diag = "in_reset_bypass_valid"
    else:
        reset_diag = "unclassified"

    return {
        "bypass_route": bypass_route,
        "bypass_replsnp": frame.request.repl_snp,
        "bypass_dep_match": "matched" if dep_match else "none",
        "io_in_valid": valid,
        "alloc_action": alloc_action,
        "alloc_occupancy_before": occupancy,
        "io_out_valid": actual_valid,
        "io_out_ready": out_ready,
        "issue_valid_ready": valid_ready,
        "issue_source": source_credit,
        "issue_ready_count": ready_count,
        "issue_stall_phase": stall_phase,
        "issue_ready_transition": ready_transition,
        "buffer_full_state": full_state,
        "full_bypass_accept": full_bypass_accept,
        "full_overflow_diag": full_overflow_diag,
        "concurrent_event": concurrent_event,
        "buffer_slot_state": "full" if occupancy >= 16 else "has_free_slot",
        "concurrent_new_item": concurrent_new_item,
        "dep_match_outcome": dep_outcome,
        "dep_match_multi": dep_multi,
        "ack_class": ack_class,
        "ack_waiter_count": prediction.ack_waiter_count,
        "out_valid_ready": valid_ready,
        "out_source": source_credit,
        "out_const_fields": out_const_fields,
        "out_const_violation": out_const_violation,
        "reset_phase": reset_phase,
        "post_reset_outcome": post_reset_outcome,
        "reset_diag": reset_diag,
    }


class SnoopUnitChecker:
    """Full-vector comparator and per-UID ledger for one SnoopUnit run."""

    def __init__(self) -> None:
        self.entries: dict[int, LedgerEntry] = {}
        self.observed_handshakes: list[HandshakeEvent] = []

    def _record_offered_and_accepted(
        self,
        cycle_index: int,
        prediction: CyclePrediction,
        frame,
    ) -> None:
        uid = prediction.offer_uid
        if uid is not None:
            accepted = prediction.input_accepted
            source = None
            wait_id = None
            if accepted:
                source = "bypass" if prediction.bypass_handshake else "buffer"
                if prediction.alloc and prediction.dep_match:
                    wait_id = prediction.wait_id
            self.entries[uid] = LedgerEntry(
                uid=uid,
                payload=frame.request,
                offered_cycle=cycle_index,
                accepted_cycle=cycle_index if accepted else None,
                source=source,
                wait_id=wait_id,
            )

    def build_observed_handshake(
        self, cycle_index: int, snapshot: CycleSnapshot, prediction: CyclePrediction
    ) -> HandshakeEvent | None:
        frame = snapshot.frame
        if not (snapshot.outputs.valid and frame.out_ready):
            return None
        payload = request_from_output(snapshot.outputs)
        if prediction.event is not None:
            event = prediction.event
            return HandshakeEvent(
                cycle_index=cycle_index,
                uid=event.uid,
                source=event.source,
                payload=payload,
                slot_index=event.slot_index,
                accepted_cycle=event.accepted_cycle,
            )
        return HandshakeEvent(
            cycle_index=cycle_index,
            uid=None,
            source="unexpected",
            payload=payload,
            slot_index=None,
            accepted_cycle=None,
        )

    def observe(
        self,
        cycle_index: int,
        snapshot: CycleSnapshot,
        prediction: CyclePrediction,
        coverage_snapshot: dict[str, object] | None = None,
    ) -> HandshakeEvent | None:
        """Update the per-UID ledger, then compare the full output vector.

        Ledger/protocol diagnostics are collected first but never prevent the
        full-vector comparison from running: data mismatches surface as a
        ``ScoreboardMismatch`` and are not masked by secondary accounting
        errors.
        """
        frame = snapshot.frame
        handshake = self.build_observed_handshake(cycle_index, snapshot, prediction)
        protocol_error: SnoopUnitEnvironmentError | None = None

        try:
            if prediction.reset_asserted:
                for entry in self.entries.values():
                    if entry.outstanding:
                        entry.cancelled_cycle = cycle_index
            self._record_offered_and_accepted(cycle_index, prediction, frame)

            if handshake is not None:
                self.observed_handshakes.append(handshake)

            if (
                handshake is not None
                and handshake.uid is not None
                and handshake.source != "unexpected"
            ):
                entry = self.entries.get(handshake.uid)
                if entry is None or entry.accepted_cycle is None:
                    protocol_error = SnoopUnitEnvironmentError(
                        f"cycle {cycle_index}: observed completion for unaccepted uid "
                        f"{handshake.uid}"
                    )
                elif entry.cancelled_cycle is not None:
                    protocol_error = SnoopUnitEnvironmentError(
                        f"cycle {cycle_index}: observed completion for cancelled uid "
                        f"{handshake.uid}"
                    )
                elif entry.completed_cycle is not None:
                    protocol_error = SnoopUnitEnvironmentError(
                        f"cycle {cycle_index}: duplicate completion for uid "
                        f"{handshake.uid}"
                    )
                else:
                    entry.completed_cycle = cycle_index
        except SnoopUnitEnvironmentError as error:
            protocol_error = error

        compare_output_snapshot(cycle_index, prediction.output, snapshot.outputs)

        if protocol_error is not None:
            raise protocol_error
        return handshake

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

    def has_outstanding(self) -> bool:
        return any(entry.outstanding for entry in self.entries.values())


__all__ = [
    "SnoopUnitChecker",
    "build_coverage_snapshot",
    "compare_output_snapshot",
]
