"""Independent reference model and cycle checker for MissTrack.

The model is written from the documented candidate requirements
(ut_project/docs/spec/design/MissTrack.md sections 7.2, 7.8 and 7.9) and never
reads DUT outputs or internal signals.  It maintains the full table/pointer/
s1 state in Python, including the two open-state dimensions from the specs:

* RRArbiter lastGrant has no reset in the generated RTL, so the model keeps
  all four possible initial values as a small set of states until a single
  request grant or an observable query result resolves the ambiguity;
* previousInvalidate/previousClear/entries/nextVictim/s1 reset asynchronously.

Every cycle snapshot from the real DUT is compared against the model's allowed
output set before the same model state is advanced for the next cycle.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

try:
    from toffee import Scoreboard
except Exception:  # pragma: no cover - allows static import without toffee
    Scoreboard = None

from transactions import (
    ENTRIES,
    LANES,
    WAYS,
    CycleInput,
    CycleSnapshot,
    dcache_idx,
    popcount,
    source_vline,
    way_index,
)


class CycleCheckError(AssertionError):
    """A real DUT io_spec snapshot disagreed with the independent model."""


class OutstandingObligationError(AssertionError):
    """A query was accepted without its t+1 response being observed/checked."""


@dataclass(frozen=True)
class Entry:
    valid: bool
    idx: int
    src_vline: int
    way_index: int


@dataclass(frozen=True)
class PreviousInvalidate:
    valid: bool = False
    idx: int = 0
    way: int = 0


@dataclass(frozen=True)
class ModelState:
    entries: tuple[Entry, ...]
    next_victim: int
    previous_clear: bool
    previous_invalidate: PreviousInvalidate
    s1_resident: tuple[bool, bool, bool]
    s1_sampled: tuple[bool, bool, bool]
    last_grant: int

    def with_entries(self, entries: list[Entry]) -> "ModelState":
        return replace(self, entries=tuple(entries))


@dataclass(frozen=True)
class StepState:
    """Trace of one state's edge update (also useful for coverage/checking)."""

    state: ModelState
    s0_match_counts: tuple[int, int, int]
    s0_resident: tuple[bool, bool, bool]
    raw_event_valid: tuple[bool, bool, bool, bool]
    canonical_valid: tuple[bool, bool, bool, bool]
    invalidated_entries: tuple[int, ...]
    refreshed_entries: tuple[int, ...]
    insert_requests: tuple[int, ...]
    winner_channel: int | None
    victim: int | None


def _empty_entry() -> Entry:
    return Entry(False, 0, 0, 0)


def _empty_entries() -> tuple[Entry, ...]:
    return tuple(_empty_entry() for _ in range(ENTRIES))


def _same_slot(a: Entry, b: Entry) -> bool:
    return a.idx == b.idx and a.way_index == b.way_index


def _overlaps(idx: int, way_mask: int, inv: PreviousInvalidate) -> bool:
    return bool(inv.valid and inv.idx == idx and (inv.way & way_mask) != 0)


def _reset_state(state: ModelState) -> ModelState:
    # Asynchronous reset clears table/pointer/previous/s1, but the RRArbiter
    # lastGrant register is not in the reset domain (MT-REQ-011 open).
    return ModelState(
        entries=_empty_entries(),
        next_victim=0,
        previous_clear=False,
        previous_invalidate=PreviousInvalidate(),
        s1_resident=(False, False, False),
        s1_sampled=(False, False, False),
        last_grant=state.last_grant,
    )


def _make_event_entry(vaddr: int, way: int) -> Entry:
    return Entry(
        valid=True,
        idx=dcache_idx(vaddr),
        src_vline=source_vline(vaddr),
        way_index=way_index(way),
    )


def _step_one(state: ModelState, inputs: CycleInput) -> StepState:
    inv_cur = PreviousInvalidate(
        valid=bool(inputs.invalidate_valid),
        idx=inputs.invalidate_idx,
        way=inputs.invalidate_way,
    )

    raw_valid = [False] * 4
    raw_entry: list[Entry | None] = [None] * 4

    # Event 0: install.
    if inputs.install_valid and popcount(inputs.install_way) == 1:
        idx = dcache_idx(inputs.install_vaddr)
        if not _overlaps(idx, inputs.install_way, inv_cur):
            raw_valid[0] = True
            raw_entry[0] = _make_event_entry(inputs.install_vaddr, inputs.install_way)

    # Events 1..3: lane s2 training.
    for lane in range(LANES):
        way = inputs.s2_way[lane]
        if inputs.s2_valid[lane] and popcount(way) == 1 and not state.previous_clear:
            idx = dcache_idx(inputs.s2_vaddr[lane])
            if not _overlaps(idx, way, inv_cur) and not _overlaps(
                idx, way, state.previous_invalidate
            ):
                raw_valid[1 + lane] = True
                raw_entry[1 + lane] = _make_event_entry(inputs.s2_vaddr[lane], way)

    # Canonical per-slot merge: install > lane0 > lane1 > lane2.
    canonical = list(raw_valid)
    for i in range(1, 4):
        if raw_valid[i]:
            for j in range(i):
                if raw_valid[j] and _same_slot(raw_entry[j], raw_entry[i]):
                    canonical[i] = False
                    break

    # Existing table maintenance: invalidate first, then refresh src_vline.
    maintained = list(state.entries)
    invalidated: list[int] = []
    for i, entry in enumerate(maintained):
        if entry.valid and _overlaps(entry.idx, 1 << entry.way_index, inv_cur):
            invalidated.append(i)
            maintained[i] = replace(entry, valid=False)

    event_matches: list[list[int]] = []
    refreshed: list[int] = []
    for j in range(4):
        matches: list[int] = []
        if canonical[j]:
            bits = raw_entry[j]
            for i, entry in enumerate(state.entries):
                if entry.valid and _same_slot(entry, bits):
                    matches.append(i)
            if matches:
                refreshed.extend(matches)
                for i in matches:
                    maintained[i] = replace(maintained[i], src_vline=bits.src_vline)
        event_matches.append(matches)

    # New-slot insertion requests (blocked by io_clear).
    requests: list[int] = []
    if not inputs.clear:
        for j in range(4):
            if canonical[j] and not event_matches[j]:
                requests.append(j)

    winner: int | None = None
    if requests:
        # RRArbiter4 rotates from lastGrant+1 over channels 0..3.
        for offset in range(1, 5):
            channel = (state.last_grant + offset) % 4
            if channel in requests:
                winner = channel
                break
    next_last_grant = winner if winner is not None else state.last_grant

    victim: int | None = None
    next_entries = maintained
    next_victim = state.next_victim
    if inputs.clear:
        next_victim = 0
        next_entries = [replace(entry, valid=False) for entry in maintained]
    elif winner is not None:
        invalid_slots = [i for i, entry in enumerate(maintained) if not entry.valid]
        victim = min(invalid_slots) if invalid_slots else state.next_victim
        winner_bits = raw_entry[winner]
        next_entries = list(maintained)
        next_entries[victim] = replace(winner_bits, valid=True)
        next_victim = 0 if victim == ENTRIES - 1 else victim + 1

    # S0 query compares pre-maintenance entries and is suppressed by clear.
    match_counts: list[int] = []
    s0_resident: list[bool] = []
    for lane in range(LANES):
        line = source_vline(inputs.s0_vaddr[lane])
        count = sum(1 for entry in state.entries if entry.valid and entry.src_vline == line)
        match_counts.append(count)
        s0_resident.append(count == 1 and not inputs.clear)

    new_state = ModelState(
        entries=tuple(next_entries),
        next_victim=next_victim,
        previous_clear=bool(inputs.clear),
        previous_invalidate=inv_cur,
        s1_resident=tuple(s0_resident),
        s1_sampled=tuple(bool(v) for v in inputs.s0_valid),
        last_grant=next_last_grant,
    )
    return StepState(
        state=new_state,
        s0_match_counts=tuple(match_counts),
        s0_resident=tuple(s0_resident),
        raw_event_valid=tuple(raw_valid),
        canonical_valid=tuple(canonical),
        invalidated_entries=tuple(invalidated),
        refreshed_entries=tuple(sorted(set(refreshed))),
        insert_requests=tuple(requests),
        winner_channel=winner,
        victim=victim,
    )


class MissTrackReferenceModel:
    """Nondeterministic-open but otherwise cycle-accurate independent model."""

    def __init__(self) -> None:
        self.states: tuple[ModelState, ...] = self._initial_states()
        self.async_resets = 0
        self.applied_cycles = 0

    @staticmethod
    def _initial_states() -> tuple[ModelState, ...]:
        # Fresh DUT has been asynchronously reset by the fixture; only the
        # non-reset RRArbiter lastGrant is unknown (0..3 candidate values).
        return tuple(
            ModelState(
                entries=_empty_entries(),
                next_victim=0,
                previous_clear=False,
                previous_invalidate=PreviousInvalidate(),
                s1_resident=(False, False, False),
                s1_sampled=(False, False, False),
                last_grant=grant,
            )
            for grant in range(4)
        )

    @staticmethod
    def output_for(state: ModelState, inputs: CycleInput) -> tuple[int, int, int]:
        """Return the io_spec tuple this model state predicts at the edge."""
        if inputs.reset:
            return (0, 0, 0)
        return tuple(
            1
            if (not state.s1_resident[lane]) and state.s1_sampled[lane] and not inputs.clear
            else 0
            for lane in range(LANES)
        )

    def expected_outputs(self, inputs: CycleInput) -> tuple[tuple[int, int, int], ...]:
        """Return every allowed io_spec tuple for the upcoming edge snapshot."""
        allowed = {self.output_for(state, inputs) for state in self.states}
        return tuple(sorted(allowed))

    def is_exact(self, inputs: CycleInput) -> bool:
        return len(self.expected_outputs(inputs)) == 1

    def apply(self, inputs: CycleInput) -> tuple[StepState, ...]:
        """Advance the model through the rising edge sampling inputs."""
        self.applied_cycles += 1
        if inputs.reset:
            new_states = []
            steps = []
            for state in self.states:
                reset_state = _reset_state(state)
                new_states.append(reset_state)
                steps.append(
                    StepState(
                        state=reset_state,
                        s0_match_counts=(0, 0, 0),
                        s0_resident=(False, False, False),
                        raw_event_valid=(False, False, False, False),
                        canonical_valid=(False, False, False, False),
                        invalidated_entries=(),
                        refreshed_entries=(),
                        insert_requests=(),
                        winner_channel=None,
                        victim=None,
                    )
                )
            self.states = tuple(dict.fromkeys(new_states))
            return tuple(steps)

        steps = []
        new_states = []
        for state in self.states:
            step = _step_one(state, inputs)
            steps.append(step)
            new_states.append(step.state)
        self.states = tuple(dict.fromkeys(new_states))
        return tuple(steps)

    def async_reset(self) -> None:
        """Apply an asynchronous reset assertion without a clock edge."""
        self.async_resets += 1
        self.states = tuple(dict.fromkeys(_reset_state(state) for state in self.states))

    @property
    def is_ambiguous(self) -> bool:
        return len(self.states) > 1

    def state_summary(self) -> str:
        parts = []
        for state in self.states:
            valid_count = sum(1 for entry in state.entries if entry.valid)
            parts.append(
                f"(valid={valid_count},nextVictim={state.next_victim},lastGrant={state.last_grant})"
            )
        return "states=[" + ",".join(parts) + "]"


class CycleChecker:
    """Compare snapshots through a Toffee Scoreboard and track obligations."""

    def __init__(self, model: MissTrackReferenceModel | None = None) -> None:
        self.model = model or MissTrackReferenceModel()
        self.scoreboard = Scoreboard("misstrack.cycle") if Scoreboard is not None else None
        self.checked_cycles = 0
        self.open_cycles = 0
        self.pending_query_lanes: tuple[int, ...] = ()
        self.last_settled_lanes: tuple[int, ...] = ()
        self.last_accepted_lanes: tuple[int, ...] = ()
        self.completed_queries = 0
        self.last_error: str | None = None
        self._finished = False
        self.pending_query_info: dict[int, dict[str, Any]] = {}
        self.last_trace: dict[str, Any] | None = None
        self._history_s0_valid: list[tuple[int, int, int]] = []

    @staticmethod
    def _match_count(state: ModelState, vaddr: int) -> int:
        line = source_vline(vaddr)
        return sum(1 for entry in state.entries if entry.valid and entry.src_vline == line)

    def check_and_advance(self, snapshot: CycleSnapshot) -> tuple[tuple[int, int, int], ...]:
        if self._finished:
            raise CycleCheckError("checker already finished; no new cycle may be checked")
        inputs = snapshot.inputs
        expected_set = self.model.expected_outputs(inputs)
        actual = snapshot.spec
        if actual not in expected_set:
            self.last_error = (
                f"cycle {self.checked_cycles}: io_spec mismatch at tick={snapshot.tick}: "
                f"expected one of {sorted(expected_set)}, actual={actual}; "
                f"inputs: {inputs.summary()}; model {self.model.state_summary()}"
            )
            raise CycleCheckError(self.last_error)
        if self.scoreboard is not None and len(expected_set) == 1:
            try:
                self.scoreboard.check(expected=expected_set[0], actual=actual)
            except Exception as exc:  # pragma: no cover - Scoreboard mismatch path
                self.last_error = (
                    f"cycle {self.checked_cycles}: scoreboard rejected io_spec={actual} "
                    f"expected={expected_set[0]}: {exc}"
                )
                raise CycleCheckError(self.last_error) from exc
        if len(expected_set) > 1:
            self.open_cycles += 1

        # Narrow the open-state set to states consistent with the observed
        # output; this is observation-based refinement of the open RR initial
        # state and never changes the comparison result above.
        consistent = tuple(
            state
            for state in self.model.states
            if self.model.output_for(state, inputs) == actual
        )
        if consistent:
            self.model.states = consistent
        pre_states = self.model.states
        pre_state = pre_states[0] if len(pre_states) == 1 else None

        # The snapshot's outputs settle all queries issued at the previous edge.
        settled = self.pending_query_lanes
        settled_info = {
            lane: self.pending_query_info.get(lane) for lane in settled
        }
        self.last_settled_lanes = settled
        self.completed_queries += len(settled)
        if inputs.reset:
            accepted = ()
        else:
            accepted = inputs.s0_lanes()
        self.last_accepted_lanes = accepted

        # Record per-query match counts before the edge update for the t+1
        # comparison and for coverage classification.
        new_pending_info: dict[int, dict[str, Any]] = {}
        for lane in accepted:
            vaddr = inputs.s0_vaddr[lane]
            counts = {self._match_count(state, vaddr) for state in pre_states}
            match_count = next(iter(counts)) if len(counts) == 1 else None
            new_pending_info[lane] = {
                "vaddr": vaddr,
                "match_count": match_count,
                "prev_s0_valid": (
                    self._history_s0_valid[-1][lane]
                    if self._history_s0_valid
                    else 0
                ),
                "prev2_s0_valid": (
                    self._history_s0_valid[-2][lane]
                    if len(self._history_s0_valid) >= 2
                    else 0
                ),
            }
        would_be_spec = None
        if pre_state is not None:
            would_be_spec = tuple(
                bool((not pre_state.s1_resident[lane]) and pre_state.s1_sampled[lane])
                for lane in range(LANES)
            )
        steps = self.model.apply(inputs)
        self.last_trace = {
            "snapshot": snapshot,
            "inputs": inputs,
            "pre_states": pre_states,
            "pre_state": pre_state,
            "steps": steps,
            "settled_info": settled_info,
            "accepted": accepted,
            "would_be_spec": would_be_spec,
            "history_s0_valid": tuple(self._history_s0_valid),
        }
        self._history_s0_valid.append(tuple(inputs.s0_valid))
        if len(self._history_s0_valid) > 3:
            del self._history_s0_valid[0]
        self.pending_query_info = new_pending_info
        self.pending_query_lanes = accepted
        self.checked_cycles += 1
        return expected_set

    def outstanding_queries(self) -> tuple[int, ...]:
        return self.pending_query_lanes

    def finish(self, *, timeout_cycles: int, observe_cycles: int = 0) -> dict[str, Any]:
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if self.pending_query_lanes:
            raise OutstandingObligationError(
                "unsettled s0 queries from the last edge need a t+1 observation: "
                f"lanes={self.pending_query_lanes}; drive an observe cycle before finish"
            )
        self._finished = True
        return {
            "checked_cycles": self.checked_cycles,
            "open_cycles": self.open_cycles,
            "completed_queries": self.completed_queries,
            "pending_queries": (),
            "timeout_cycles": timeout_cycles,
            "observe_cycles": observe_cycles,
        }
