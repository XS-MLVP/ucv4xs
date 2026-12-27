"""Functional coverage definitions and monitor hooks for PBestOffsetPrefetch.

Each point describes a DUT observation. Scenario and checkpoint IDs provide
traceability. Only the monitor consumes actual, phase-aligned DUT observations.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import Iff

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import BoreCommand, BoreReturn, Edge, ReqPayload


def _point(checkpoint, scenarios, *outcomes):
    name = checkpoint.removeprefix("C-").lower().replace("-", "_")
    return CoverPointDef(
        name,
        {outcome: Bin.values(outcome) for outcome in outcomes},
        iff=Iff(f"{name}_observed"),
        description=f"{checkpoint} ({scenarios})",
    )


INGRESS = CoverGroupDef("ingress", (
    _point("C-TRAIN-FIRE", "S-TRAIN-ACCEPT, S-TRAIN-FANOUT",
           "idle", "blocked", "accepted"),
    _point("C-TRAIN-FANOUT", "S-TRAIN-FANOUT",
           "teacher_issued", "student_accepted", "history_inserted",
           "history_full_drop", "rrt_read_refused"),
))

GENERATION = CoverGroupDef("generation", (
    _point("C-GEN-ADDR", "S-GEN-PAGE",
           "positive_in_page", "positive_cross_page",
           "negative_in_page", "negative_cross_page"),
    _point("C-GEN-GATE", "S-GEN-GATE",
           "teacher_selected", "student_selected", "old_conf_13_registers",
           "old_conf_14_suppresses", "publish_edge_uses_old_conf"),
    _point("C-GEN-OWN", "S-GEN-OWN",
           "held", "transferred", "transferred_and_replaced"),
))

RETIREMENT = CoverGroupDef("retirement", (
    _point("C-REQ-SLOT", "S-REQ-SLOT",
           "first_available", "multi_edge_wait", "ordered_drain",
           "full_slot_dequeue_without_replacement"),
    _point("C-REQ-MASK", "S-REQ-MASK",
           "closed_internal_consume", "closed_retained_then_visible"),
    _point("C-REQ-FIELDS", "S-REQ-FIELDS",
           "unbuffered_need_t_0", "unbuffered_need_t_1",
           "buffered_need_t_0", "buffered_need_t_1"),
))

CONTROL = CoverGroupDef("control", (
    _point("C-CTRL-SEND", "S-CTRL-SEND",
           "enabled_feedback_0_suppressed", "enabled_feedback_1_delivered",
           "enabled_feedback_2_delivered", "enabled_feedback_3_delivered",
           "disabled_nonzero_suppressed"),
    _point("C-CTRL-DELAY", "S-CTRL-DELAY",
           "zero_loads_default", "loads_one", "loads_maximum", "old_count_isolated"),
))

HISTORY = CoverGroupDef("history", (
    _point("C-HIST-FIFO", "S-HIST-FIFO",
           "insert_at_fifteen", "drop_at_sixteen", "full_release_and_drop", "wrap"),
    _point("C-HIST-DELAY", "S-HIST-MATURE",
           "immature_head", "mature_head_waits", "mature_head_writes",
           "younger_mature_does_not_bypass"),
))

RRT = CoverGroupDef("rrt", (
    _point("C-RRT-ARB", "S-RRT-ARB",
           "normal_read_write_conflict", "sweep_refuses_read", "sweep_refuses_write"),
    _point("C-RRT-MATCH", "S-RRT-MATCH",
           "hit", "wrong_tag", "invalid", "truncation_alias"),
    _point("C-RRT-RETURN", "S-RRT-MATCH, S-RRT-PHASE",
           "read_refused", "return_consumed", "late_return", "reset_filters_return"),
))

TEACHER = CoverGroupDef("teacher", (
    _point("C-TEACH-ROUND", "S-TEACH-ROUND",
           "sweep_refused_test_advances", "candidate_wrap", "final_round"),
    _point("C-TEACH-SCORE", "S-TEACH-SCORE",
           "tie_keeps_winner", "strict_overtake", "early_limit", "last_response_changes_winner"),
    _point("C-TEACH-PUBLISH", "S-TEACH-PUBLISH",
           "nonzero_score", "all_zero", "public_and_student_phases"),
))

STUDENT = CoverGroupDef("student", (
    _point("C-STUD-QUERY", "S-STUD-QUERY",
           *(f"bank_{bank}_hit" for bank in range(8)),
           "all_miss_consumed", "invalid_excluded", "count_wrap"),
    _point("C-STUD-UPDATE", "S-STUD-UPDATE",
           "first_write_clears_row", "later_write_preserves_bits",
           "no_candidate_busy", "cross_page_busy"),
    _point("C-STUD-RANK", "S-STUD-RANK",
           "best", "worst", "victim", "signed_tie_break",
           "last_response_separates_generations"),
    _point("C-STUD-SELECT", "S-STUD-SELECT",
           "below_threshold_boundary", "at_threshold_boundary", "matched_candidate",
           "first_free_slot", "full_pool_victim", "old_pool_selection", "cleanup"),
))

RESET = CoverGroupDef("reset", (
    _point("C-RESET-STATE", "S-RESET-EPOCH",
           "idle_reset", "pending_revoked_before_edge", "old_epoch_quiet",
           "new_epoch_accepts", "internal_qualifiers_cleared"),
    _point("C-RESET-SWEEP", "S-RESET-SWEEP, S-RESET-HOLD",
           "all_rrt_rows_zero", "student_words_retained",
           "hold_preserves_target_and_clears_neighbors",
           "physical_first_and_last", "physical_single_skip"),
))

DFT_BANKS = ("rrt", *(f"student_{bank}" for bank in range(8)))

DFT = CoverGroupDef("dft", (
    _point("C-DFT-SELECT", "S-DFT-SELECT",
           *(f"{bank}_selected" for bank in DFT_BANKS),
           *(f"{bank}_unselected" for bank in DFT_BANKS)),
    _point("C-DFT-WRITE", "S-DFT-WRITE, S-DFT-READWRITE",
           "rrt_whole_word", "student_partial_mask", "student_zero_mask",
           "student_unselected_bits", "hold_preserves_word",
           "physical_write", "concurrent_write"),
    _point("C-DFT-READ", "S-DFT-READ, S-DFT-READWRITE",
           "rrt_read", "student_read", "read_with_hold", "write_only_holds_return",
           "functional_read", "concurrent_read"),
))

COVERAGE_DEFS = {
    "ingress": INGRESS,
    "generation": GENERATION,
    "retirement": RETIREMENT,
    "control": CONTROL,
    "history": HISTORY,
    "rrt": RRT,
    "teacher": TEACHER,
    "student": STUDENT,
    "reset": RESET,
    "dft": DFT,
}


# External evidence obligations. They have no independently confirmed bin
# semantics. Keep this partition auditable without creating runtime samples.
OPEN_CHECKPOINTS = {
    "C-OPEN-HS": ("OPEN-HANDSHAKE", "S-OPEN-HS"),
    "C-OPEN-FIELDS": ("OPEN-FIELDS", "S-OPEN-FIELDS"),
    "C-OPEN-HIST": ("OPEN-HISTORY", "S-OPEN-HIST"),
    "C-OPEN-LEARN": ("OPEN-LEARN", "S-OPEN-LEARN"),
    "C-OPEN-DFT": ("OPEN-DFT", "S-OPEN-DFT"),
    "C-OPEN-PROV": ("OPEN-PROVENANCE", "S-OPEN-PROV"),
    "C-OPEN-ORACLE": ("OPEN-ORACLE", "S-OPEN-ORACLE"),
}


def make_groups(*, capture=True):
    """Create one set of functional coverage groups per monitor lifetime."""
    return {
        family: definition.instantiate(f"p_best_offset_prefetch.{family}", capture=capture)
        for family, definition in COVERAGE_DEFS.items()
    }


class FunctionalCoverage:
    """Consume real observations from the monitor's checked transaction path.

    The caller supplies qualified, correlated, completed windows as described
    in the verification specification. Maintain one instance per monitor.
    """

    def __init__(self, *, capture=True):
        self.groups = make_groups(capture=capture)
        self._seen = {}

    def _sample(self, family, point, outcome, epoch, cycle, *, bank=None, observation=None):
        identity = (family, point, epoch, cycle, bank, observation)
        previous = self._seen.get(identity)
        if previous is not None:
            if previous != outcome:
                raise ValueError(f"Inconsistent observation for {identity}: {previous} and {outcome}")
            return
        # Each Toffee group has independently timed points. Iff gates the
        # points with no observation on this event.
        sample = {f"{item.name}_observed": False for item in COVERAGE_DEFS[family].points}
        sample[f"{point}_observed"] = True
        sample[point] = outcome
        self.groups[family].sample(sample)
        self._seen[identity] = outcome

    def sample_train(self, edge: Edge):
        """C-TRAIN-FIRE: sampled once per checked, operational TRAIN edge."""
        outcome = "idle"
        if edge.train_valid:
            outcome = "accepted" if edge.train_ready else "blocked"
        self._sample("ingress", "train_fire", outcome, edge.epoch, edge.cycle)

    def sample_generated(self, train: Edge, *, offset: int, new_valid: bool):
        """C-GEN-ADDR: actual old offset and settled post-E new-item valid.

        Caller isolates page eligibility: empty generation, known open
        non-page gates at E, and an accepted TRAIN. Compare the address and
        attributes independently and close the request/suppression window.
        """
        if not train.train_fire or not -64 <= offset <= 63 or offset == 0:
            return
        next_block = train.train_block + offset
        if not 0 <= next_block < (1 << 42):
            return
        in_page = train.train_block // 64 == next_block // 64
        # Adjacent examples must straddle the boundary for the observed offset.
        boundary = 64 - offset if offset > 0 else -offset
        if (not 0 < boundary < 64 or train.train_block % 64 not in (boundary - 1, boundary)
                or new_valid != in_page):
            return
        direction = "positive" if offset > 0 else "negative"
        result = "in_page" if in_page else "cross_page"
        self._sample("generation", "gen_addr", f"{direction}_{result}",
                     train.epoch, train.cycle)

    def sample_request(self, train: Edge, request: Edge, *, waiting=()):
        """C-REQ-SLOT/C-REQ-FIELDS: real transfer with its matched TRAIN.

        The caller verifies the seven output fields and identity, and
        establishes empty-path bypass for E+1 or a stored item for the
        observed contiguous wait. Waiting samples are oldest first.
        """
        payload = request.req_payload
        if (not train.train_fire or not request.req_fire or payload is None
                or request.epoch != train.epoch or request.cycle <= train.cycle):
            return

        if not waiting and request.cycle == train.cycle + 1:
            path = "unbuffered"
            self._sample("retirement", "req_slot", "first_available",
                         request.epoch, request.cycle)
        elif waiting and waiting[0].cycle > train.cycle and all(
            edge.epoch == request.epoch
            and edge.cycle == request.cycle - len(waiting) + index
            and edge.req_valid and not edge.req_ready and edge.req_payload == payload
            for index, edge in enumerate(waiting)
        ):
            path = "buffered"
            if len(waiting) >= 2:
                self._sample("retirement", "req_slot", "multi_edge_wait",
                             request.epoch, request.cycle)
        else:
            return

        self._sample("retirement", "req_fields", f"{path}_need_t_{int(payload.need_t)}",
                     request.epoch, request.cycle)

    def sample_ordered_drain(self, transfers):
        """C-REQ-SLOT: completed, checked (TRAIN, REQ) pairs, in REQ order.

        Submit the two-item drain only after the two following quiet edges.
        The caller closes the full pending set against its independent FIFO.
        """
        if len(transfers) != 2:
            return
        (train_a, request_a), (train_b, request_b) = transfers
        if (
            train_a.epoch == train_b.epoch == request_a.epoch == request_b.epoch
            and train_a.cycle < train_b.cycle < request_a.cycle < request_b.cycle
            and train_a.train_fire and train_b.train_fire
            and request_a.req_fire and request_b.req_fire
        ):
            self._sample("retirement", "req_slot", "ordered_drain",
                         request_b.epoch, request_b.cycle)

    def sample_full_slot_release(self, release, following):
        """Credit the observed dequeue without a same-edge slot replacement."""
        before, after = release.before, release.after
        assert before.probes["stored"] and before.probes["candidate"] and before.edge.req_fire
        assert not after.probes["stored"] and after.probes["candidate"]
        assert following.edge.epoch == before.edge.epoch and following.edge.cycle == before.edge.cycle + 1
        assert following.edge.req_fire and following.edge.req_payload != before.edge.req_payload
        self._sample("retirement", "req_slot", "full_slot_dequeue_without_replacement",
                     before.edge.epoch, before.edge.cycle)

    def sample_send_control(self, train: Edge, window):
        """C-CTRL-SEND: steady control and settled single-TRAIN E+1..E+3.

        The caller matches the open-gate control's actual eligible candidate
        and checks each window against the same independently driven history.
        """
        if (not train.train_fire or train.req_valid or len(window) != 3
                or any(edge.epoch != train.epoch or edge.cycle != train.cycle + index
                       or edge.enable != train.enable or edge.feedback != train.feedback
                       or not edge.req_ready or edge.train_fire
                       for index, edge in enumerate(window, 1))):
            return

        valid_edges = sum(edge.req_valid for edge in window)
        if not train.enable and 1 <= train.feedback <= 3 and valid_edges == 0:
            outcome = "disabled_nonzero_suppressed"
        elif train.enable and train.feedback == 0 and valid_edges == 0:
            outcome = "enabled_feedback_0_suppressed"
        elif train.enable and 1 <= train.feedback <= 3 and valid_edges == 1:
            outcome = f"enabled_feedback_{train.feedback}_delivered"
        else:
            return
        self._sample("control", "ctrl_send", outcome, train.epoch, train.cycle)

    def sample_reset_assertion(self, epoch, cycle, *, req_valid_before, req_valid_after):
        """C-RESET-STATE: actual samples bracketing async assertion at clock low.

        The monitor confirms the reset transition propagated and the rising
        edge count stayed unchanged between these two samples.
        """
        if not req_valid_after:
            outcome = "pending_revoked_before_edge" if req_valid_before else "idle_reset"
            self._sample("reset", "reset_state", outcome, epoch, cycle)

    def sample_reset_qualifiers(self, asserted):
        """Credit the observed reset of the generation, slot and issue qualifiers."""
        p = asserted.probes
        assert asserted.reset and not asserted.clocks
        assert not any(p[name] for name in ("candidate", "stored", "confidence", "student", "disabled"))
        assert p["offset"] == 2
        self._sample("reset", "reset_state", "internal_qualifiers_cleared",
                     asserted.edge.epoch, asserted.edge.cycle, observation="qualifiers")

    def sample_reset_recovery(self, epoch, release_cycle, quiet, *, first_new=None):
        """C-RESET-STATE: new-epoch quiet edges after release and 256 sweep edges."""
        if len(quiet) < 3 or any(
            edge.epoch != epoch or edge.cycle != release_cycle + index
            or edge.req_valid or not edge.req_ready or edge.train_valid
            for index, edge in enumerate(quiet, 256)
        ):
            return
        self._sample("reset", "reset_state", "old_epoch_quiet", epoch, quiet[-1].cycle)
        if (first_new is not None and first_new.epoch == epoch
                and first_new.cycle > quiet[-1].cycle and first_new.train_fire):
            self._sample("reset", "reset_state", "new_epoch_accepts", epoch, first_new.cycle)

    def sample_reset_sweep(self, epoch, release_cycle, *, rrt_rows, student_before, student_after):
        """C-RESET-SWEEP: full address-indexed RRT and student BORE readbacks."""
        if rrt_rows.keys() == set(range(256)) and not any(rrt_rows.values()):
            self._sample("reset", "reset_sweep", "all_rrt_rows_zero", epoch, release_cycle,
                         observation="rrt_readback")
        if (student_before == student_after
                and {bank for bank, _row in student_before} == set(range(1, 9))
                and all(student_before.values())):
            self._sample("reset", "reset_sweep", "student_words_retained", epoch, release_cycle,
                         observation="student_readback")

    def sample_physical_sweep(self, first, last, *, skipped=None):
        """Credit separately checked first and last release writes, and a held edge."""
        epoch = first.edge.epoch
        assert last.edge.epoch == epoch and last.edge.cycle == first.edge.cycle + 255
        for sample, row in ((first, 0), (last, 255)):
            p = sample.probes
            assert p["sweep"] and p["ram_en"] and p["ram_write"]
            assert p["row"] == p["ram_row"] == row and p["ram_data"] == 0
        self._sample("reset", "reset_sweep", "physical_first_and_last", epoch, last.edge.cycle)
        if skipped is not None:
            before, after = skipped.before, skipped.after
            assert before.edge.epoch == epoch and before.edge.cycle == first.edge.cycle + 128
            assert before.banks[0].hold and not before.probes["ram_en"] and not before.probes["ram_write"]
            assert before.probes["row"] == 128 and after.probes["row"] == 129
            self._sample("reset", "reset_sweep", "physical_single_skip", epoch, before.edge.cycle)

    def sample_reset_hold(self, epoch, release_cycle, *, held_edges, before, control, held):
        """C-RESET-SWEEP: paired observed RRT words at rows 127, 128 and 129.

        held_edges contains actual release-edge numbers starting at 1.
        Submit after matched sweeps, a quiet sentinel and separate reads.
        """
        if (tuple(held_edges) == (129,) and len(before) == 3
                and all(before) and control == (0, 0, 0) and held == (0, before[1], 0)):
            self._sample("reset", "reset_sweep", "hold_preserves_target_and_clears_neighbors",
                         epoch, release_cycle)

    def sample_bore_return(self, observed: BoreReturn):
        """C-DFT-SELECT/C-DFT-READ: isolated command and real E..E+2 data.

        The caller checks every returned word and proves no functional
        access or earlier read is in flight. The selected address test uses
        distinct known words at addr_rd and addr and a distinct prior return.
        Use sample_bore_selection for that paired address-selection evidence.
        """
        cmd = observed.command
        if not 0 <= cmd.bank < len(DFT_BANKS):
            return

        stable = observed.before == observed.after_e == observed.after_e1 == observed.after_e2
        if cmd.selected and cmd.write and not cmd.read and stable and cmd.write_word != observed.before:
            outcome = "write_only_holds_return"
        elif (cmd.selected and cmd.read and not cmd.write
              and observed.before == observed.after_e != observed.after_e1
              and observed.after_e1 == observed.after_e2):
            outcome = "read_with_hold" if cmd.hold else ("rrt_read" if cmd.bank == 0 else "student_read")
        else:
            return
        self._sample("dft", "dft_read", outcome, cmd.epoch, cmd.cycle, bank=cmd.bank)

    def sample_functional_bore_read(self, trigger, response, tail):
        """Credit the isolated post-DFT RRT read after the word and phases matched."""
        before = trigger.before
        assert before.edge.train_fire and not before.banks[0].selected
        assert before.probes["read_trigger"] and not before.probes["ram_write"]
        assert before.read_data[0] == trigger.after.read_data[0] != response.after.read_data[0]
        assert response.after.read_data[0] == tail.after.read_data[0]
        self._sample("dft", "dft_read", "functional_read", before.edge.epoch, before.edge.cycle, bank=0)

    def sample_bore_selection(self, pair, *, addr_word, addr_rd_word):
        """C-DFT-SELECT: compared selected/unselected command pair, per bank.

        The two words are previously observed, address-indexed readbacks;
        the checker independently validates those against the input write log.
        """
        selected, unselected = pair
        on, off = selected.command, unselected.command
        if (not 0 <= on.bank < len(DFT_BANKS) or on.bank != off.bank
                or not on.selected or off.selected or not on.read or not off.read
                or on.write or off.write or on.addr != off.addr or on.addr_rd != off.addr_rd
                or on.hold or off.hold):
            return
        row_mask = 0xFF if on.bank == 0 else 0x1F
        if (on.addr & row_mask == on.addr_rd & row_mask or addr_word == addr_rd_word
                or selected.before == addr_rd_word or unselected.before == addr_rd_word):
            return
        if (selected.before == selected.after_e
                and selected.after_e1 == selected.after_e2 == addr_rd_word
                and unselected.before == unselected.after_e == unselected.after_e1 == unselected.after_e2):
            bank = DFT_BANKS[on.bank]
            self._sample("dft", "dft_select", f"{bank}_selected", on.epoch, on.cycle, bank=on.bank)
            self._sample("dft", "dft_select", f"{bank}_unselected", off.epoch, off.cycle, bank=off.bank)

    def sample_physical_bore_write(self, snapshot):
        """Credit an actual isolated write with checked address, data and active mask."""
        p = snapshot.probes
        active = [cmd for cmd in snapshot.banks if cmd.selected and cmd.write]
        assert len(active) == 1
        cmd = active[0]
        if cmd.bank == 0:
            assert p["rrt_en"] and p["rrt_write"]
        else:
            assert p["student_en"] and p["student_write"] and p["student_mask"]
        self._sample("dft", "dft_write", "physical_write",
                     cmd.epoch, cmd.cycle, bank=cmd.bank, observation="array_write")

    def sample_bore_write(self, command: BoreCommand, *, before_word, after_word):
        """C-DFT-WRITE: compare separate address-matched pre/post readbacks.

        Caller checks target, neighbor and isolated bank data from the write
        log. These bins characterize word values; RW0 needs separate probes.
        """
        cmd = command
        if not (0 <= cmd.bank < len(DFT_BANKS) and cmd.selected and cmd.write and not cmd.read):
            return
        changed_bits = cmd.write_word ^ before_word
        if not changed_bits:
            return

        if cmd.hold:
            would_change = cmd.bank == 0 or cmd.selected_bit and bool(changed_bits & cmd.write_mask)
            if not would_change or before_word != after_word:
                return
            outcome = "hold_preserves_word"
        elif cmd.bank == 0 and after_word == cmd.write_word:
            if cmd.selected_bit and cmd.write_mask:
                return
            outcome = "rrt_whole_word"
        elif (cmd.bank != 0 and not cmd.selected_bit and before_word == after_word
              and changed_bits & cmd.write_mask):
            outcome = "student_unselected_bits"
        elif cmd.bank != 0 and cmd.selected_bit and not cmd.write_mask and before_word == after_word:
            outcome = "student_zero_mask"
        elif (cmd.bank != 0 and cmd.selected_bit and 0 < cmd.write_mask < (1 << 64) - 1
              and before_word != after_word != cmd.write_word):
            outcome = "student_partial_mask"
        else:
            return
        self._sample("dft", "dft_write", outcome, cmd.epoch, cmd.cycle, bank=cmd.bank)


    @staticmethod
    def history_events(cycle, *, count, younger_ready, dequeue, previous_delay):
        """Classify only phases checked against the independent history ledger."""
        before, after = cycle.before, cycle.after
        p, q = before.probes, after.probes
        events = []
        if before.edge.train_fire:
            if p["teacher_send"]:
                events.append(("ingress", "train_fanout", "teacher_issued", before.edge))
            if p["query"] and p["query_ready"]:
                events.append(("ingress", "train_fanout", "student_accepted", before.edge))
            if p["tail"] != q["tail"]:
                events.append(("ingress", "train_fanout", "history_inserted", before.edge))
                if count == 15:
                    events.append(("history", "hist_fifo", "insert_at_fifteen", before.edge))
                loads = {0: "zero_loads_default", 1: "loads_one", 1023: "loads_maximum"}
                if before.delay in loads:
                    events.append(("control", "ctrl_delay", loads[before.delay], before.edge))
                if count and before.delay != previous_delay and p[f"count_{p['head']}"] > 0:
                    events.append(("control", "ctrl_delay", "old_count_isolated", before.edge))
            else:
                events.append(("ingress", "train_fanout", "history_full_drop", before.edge))
                events.append(("history", "hist_fifo", "drop_at_sixteen", before.edge))
            if not p["read_ready"]:
                events.extend((
                    ("ingress", "train_fanout", "rrt_read_refused", before.edge),
                    ("rrt", "rrt_arb", "sweep_refuses_read", before.edge),
                    ("rrt", "rrt_return", "read_refused", before.edge),
                    ("teacher", "teach_round", "sweep_refused_test_advances", before.edge),
                ))
            if p["teacher_ptr"] == 36 and q["teacher_ptr"] == 0:
                events.append(("teacher", "teach_round", "candidate_wrap", before.edge))
                if p["teacher_round"] == 49 and q["teacher_round"] == 50:
                    events.append(("teacher", "teach_round", "final_round", before.edge))
        if (p["head"] == 15 and q["head"] == 0) or (p["tail"] == 15 and q["tail"] == 0):
            events.append(("history", "hist_fifo", "wrap", before.edge))
        if p["history_valid"]:
            if p["history_ready"]:
                events.append(("history", "hist_delay", "mature_head_writes", before.edge))
            else:
                events.append(("history", "hist_delay", "mature_head_waits", before.edge))
                if p["sweep"]:
                    events.append(("rrt", "rrt_arb", "sweep_refuses_write", before.edge))
                elif p["teacher_send"]:
                    events.append(("rrt", "rrt_arb", "normal_read_write_conflict", before.edge))
        elif count:
            events.append(("history", "hist_delay", "immature_head", before.edge))
            if younger_ready:
                events.append(("history", "hist_delay", "younger_mature_does_not_bypass", before.edge))
        return events

    def sample_checked_events(self, events):
        """Commit classified and completed observations from transaction checkers."""
        for family, point, outcome, edge in events:
            self._sample(family, point, outcome, edge.epoch, edge.cycle, observation=outcome)


    def sample_generation_ownership(self, transitions):
        """Retired old/new UID sequence has already been compared and drained."""
        for cycle in transitions:
            before, after = cycle.before, cycle.after
            p, q = before.probes, after.probes
            if not p["candidate"]:
                continue
            if not p["enq_ready"] and q["candidate"] and not before.edge.train_fire:
                outcome = "held"
            elif p["enq_ready"] and before.edge.train_fire and q["candidate"]:
                outcome = "transferred_and_replaced"
            elif p["enq_ready"] and not before.edge.train_valid and not q["candidate"]:
                outcome = "transferred"
            else:
                continue
            self._sample("generation", "gen_own", outcome, before.edge.epoch, before.edge.cycle)

    def sample_generation_selection(self, cycle):
        """Credit a checked translation with distinct observed offset operands."""
        before, after = cycle.before, cycle.after
        p = before.probes
        if not before.edge.train_fire or not after.probes["candidate"]:
            return
        if p["teacher_offset"] == p["student_offset"]:
            return
        selected = "student" if p["student"] else "teacher"
        if p["offset"] == p[f"{selected}_offset"]:
            self._sample("generation", "gen_gate", f"{selected}_selected",
                         before.edge.epoch, before.edge.cycle, observation="offset_selection")


    def sample_generation_confidence(self, cycle):
        """Record an isolated checked page-eligible threshold pair."""
        before, after = cycle.before, cycle.after
        if not before.edge.train_fire:
            return
        confidence = before.probes["confidence"]
        if confidence == 13 and after.probes["candidate"]:
            outcome = "old_conf_13_registers"
        elif confidence == 14 and not after.probes["candidate"]:
            outcome = "old_conf_14_suppresses"
        else:
            return
        self._sample("generation", "gen_gate", outcome, before.edge.epoch,
                     before.edge.cycle, observation="confidence_threshold")
