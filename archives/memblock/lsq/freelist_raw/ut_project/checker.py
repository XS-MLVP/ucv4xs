"""Independent checker, obligation ledger and coverage sampling for BitMapFreeList_1.

Every accepted cycle request is compared against the independent
BitMapWindowModel. Both the pre-edge input-stable snapshot and the post-edge
all-channel snapshot are compared on valid canAllocate ranks; ranks with
canAllocate=0 are don't-care. The checker also records offered/accepted and
completed obligations and drives formal coverage sampling from the same
snapshot consumption path.
"""

from __future__ import annotations

from typing import Any

from toffee import Scoreboard

from model import BitMapWindowModel, ExpectedOutputs, ModelTransition
from transactions import (
    ALL_FREE_BITMAP,
    ALLOC_WIDTH,
    RESERVED_ONLY_BITMAP,
    SLOT_COUNT,
    WINDOW_SIZE,
    BitMapCycleRequest,
    CycleSnapshot,
    TransactionError,
)


class CheckerError(AssertionError):
    """Raised when environment snapshot or obligation invariants fail."""


def _payload(outputs: ExpectedOutputs, snapshot: CycleSnapshot) -> tuple[dict[str, Any], dict[str, Any]]:
    expected = {
        "can_allocate": outputs.can_allocate,
        "valid_slots": outputs.valid_slots,
        "valid_rank_slots": tuple(
            (rank, int(outputs.allocate_slots[rank]))
            for rank in outputs.valid_ranks
            if outputs.allocate_slots[rank] is not None
        ),
    }
    actual = {
        "can_allocate": snapshot.can_allocate,
        "valid_slots": snapshot.valid_slots,
        "valid_rank_slots": tuple(
            (rank, snapshot.allocate_slots[rank]) for rank in snapshot.valid_ranks
        ),
    }
    return expected, actual


class BitMapChecker:
    def __init__(self, model: BitMapWindowModel, coverage_set: Any = None) -> None:
        self.model = model
        self.coverage = coverage_set
        self.stable_scoreboard = Scoreboard("bitmapfreelist_1_stable")
        self.response_scoreboard = Scoreboard("bitmapfreelist_1_response")
        self.offered = 0
        self.accepted = 0
        self.completed = 0
        self.failed = 0
        self.idle_streak = 0
        if self.coverage is not None:
            try:
                self.coverage.sample_aux("spec_basis_aux", {"spec_basis_state": 0})
            except Exception:
                pass

    def prepare(self, request: BitMapCycleRequest) -> ModelTransition:
        transition = self.model.preview(request)
        self.offered += 1
        return transition

    def check_inputs(self, request: BitMapCycleRequest, snapshot: CycleSnapshot, label: str) -> None:
        if snapshot.reset != request.reset:
            raise CheckerError(
                f"{label}: reset mismatch: request={request.reset}, snapshot={snapshot.reset}"
            )
        if snapshot.free_bitmap != request.free_bitmap:
            raise CheckerError(
                f"{label}: freeBitmap mismatch: request=0x{request.free_bitmap:014x}, "
                f"snapshot=0x{snapshot.free_bitmap:014x}"
            )
        if snapshot.allocate_count != request.allocate_count:
            raise CheckerError(
                f"{label}: allocateCount mismatch: request={request.allocate_count}, "
                f"snapshot={snapshot.allocate_count}"
            )

    def check_output_invariants(self, snapshot: CycleSnapshot, label: str) -> None:
        if any(bit not in (0, 1) for bit in snapshot.can_allocate):
            raise CheckerError(f"{label}: non-boolean canAllocate {snapshot.can_allocate}")
        seen_zero = False
        for rank, bit in enumerate(snapshot.can_allocate):
            if bit == 0:
                seen_zero = True
            elif seen_zero:
                raise CheckerError(
                    f"{label}: non-contiguous canAllocate prefix {snapshot.can_allocate}"
                )
        valid_slots = snapshot.valid_slots
        if any(not 0 <= slot < SLOT_COUNT for slot in valid_slots):
            raise CheckerError(
                f"{label}: valid allocateSlot outside 0..55: {valid_slots}"
            )
        if len(set(valid_slots)) != len(valid_slots):
            raise CheckerError(f"{label}: duplicate slot in valid prefix: {valid_slots}")

    def check_cycle(
        self,
        transition: ModelTransition,
        *,
        pre_snapshot: CycleSnapshot,
        post_snapshot: CycleSnapshot,
        acceptance_tick: int,
    ) -> None:
        request = transition.request
        if post_snapshot.tick != acceptance_tick:
            raise CheckerError(
                f"response snapshot tick {post_snapshot.tick} != acceptance tick {acceptance_tick}"
            )
        if pre_snapshot.tick >= post_snapshot.tick:
            raise CheckerError(
                f"pre-edge snapshot tick {pre_snapshot.tick} is not before "
                f"post-edge tick {post_snapshot.tick}"
            )
        if post_snapshot.phase != "RISING_STABLE":
            raise CheckerError(f"post-edge snapshot has phase {post_snapshot.phase}")
        self.check_inputs(request, pre_snapshot, "pre-edge")
        self.check_inputs(request, post_snapshot, "post-edge")
        self.accepted += 1

        self.check_output_invariants(post_snapshot, "post-edge")
        if transition.is_reset:
            # Async reset may still be settling at the pre-edge phase; only the
            # post-edge reset state is compared.
            self.check_output_invariants(pre_snapshot, "pre-edge")
        else:
            self.check_output_invariants(pre_snapshot, "pre-edge")
            exp_pre, act_pre = _payload(transition.pre_outputs, pre_snapshot)
            self.stable_scoreboard.check(expected=exp_pre, actual=act_pre)

        exp_post, act_post = _payload(transition.post_outputs, post_snapshot)
        self.response_scoreboard.check(expected=exp_post, actual=act_post)

        self.model.apply(transition)
        self.completed += 1
        self._sample_coverage(transition, pre_snapshot, post_snapshot)

    def _sample_coverage(
        self,
        transition: ModelTransition,
        pre_snapshot: CycleSnapshot,
        post_snapshot: CycleSnapshot,
    ) -> None:
        if self.coverage is None:
            return
        request = transition.request

        # Legal-domain guard is sampled for every legally accepted cycle.
        reserved_retained = 1
        if request.reset == 1:
            reserved_retained = int(
                (request.free_bitmap & RESERVED_ONLY_BITMAP) == RESERVED_ONLY_BITMAP
            )
        else:
            reserved_retained = int(
                (request.free_bitmap & transition.pre_reserved_mask)
                == transition.pre_reserved_mask
            )
        self.coverage.sample(
            "legal_domain_guard",
            {
                "legal_domain_ok": 1,
                "allocate_count_legal": request.allocate_count,
                "freebitmap_state": request.free_bitmap,
                "reserved_bits_retained": reserved_retained,
            },
        )

        if transition.is_reset:
            self.idle_streak = 0
            return

        if (
            request.allocate_count == 0
            and not transition.refill_eligible
            and (
                transition.pre_window_count == WINDOW_SIZE
                or len(transition.refill_candidates) == 0
            )
        ):
            self.idle_streak += 1
            cause = 1 if transition.pre_window_count == WINDOW_SIZE else 2
            self.coverage.sample(
                "idle_hold",
                {
                    "idle_cause": cause,
                    "hold_cycles": self.idle_streak,
                    "allocate_count": 0,
                },
            )
        else:
            self.idle_streak = 0

        if transition.refill_selected:
            candidates = transition.refill_candidates
            ccount = min(len(candidates), 4)
            if all(slot < 6 for slot in candidates):
                region = 1
            elif all(slot >= 50 for slot in candidates):
                region = 2
            else:
                region = 3
            self.coverage.sample(
                "refill_selection",
                {
                    "candidate_count": ccount,
                    "slot_region": region,
                    "appended_count": len(transition.refill_selected),
                },
            )

        avail = len(transition.refill_candidates)
        pre_count = transition.pre_window_count
        alloc = request.allocate_count
        latency_case = None
        if transition.released_slots and transition.new_release_visible_same_cycle == 0:
            latency_case = 1
        elif pre_count == WINDOW_SIZE and alloc == ALLOC_WIDTH and avail > 0:
            latency_case = 2
        elif pre_count == 5 and alloc == 1 and avail > 0:
            latency_case = 3
        elif pre_count == 4 and avail >= 2:
            latency_case = 4
        if latency_case is not None:
            self.coverage.sample(
                "refill_latency",
                {
                    "latency_case": latency_case,
                    "initial_window_count": pre_count,
                    "new_release_visible_same_cycle": transition.new_release_visible_same_cycle,
                    "refill_eligible": int(transition.refill_eligible),
                },
            )

        post_count = transition.post_window_count
        effective = post_snapshot.effective_candidates
        released_n = len(transition.released_slots)
        capacity_event = 0
        if released_n and pre_count == 0:
            if released_n == 1:
                capacity_event = 4
            elif released_n == 2:
                capacity_event = 5
            else:
                capacity_event = 6
        elif post_count == 0:
            capacity_event = 1
        elif post_count == 1:
            capacity_event = 2
        elif post_count == 2:
            capacity_event = 3
        self.coverage.sample(
            "capacity_window",
            {
                "window_count": post_count,
                "effective_candidates": effective,
                "capacity_event": capacity_event,
            },
        )

        if transition.delivered_slots:
            delivered = transition.delivered_slots
            boundary = [slot for slot in delivered if slot in (0, 5, 6, 55)]
            round_index = transition.next_round_index
            wrap_event = (
                1
                if transition.wrap_slot55_to_0
                else (2 if transition.wrap_headptr_mod6 else 0)
            )
            unique_ok = int(
                len(set(delivered)) == len(delivered)
                and all(0 <= slot < SLOT_COUNT for slot in delivered)
            )
            in_flight_dup = int(
                any(slot in self.model.held for slot in delivered)
            )
            samples = boundary if boundary else [delivered[0]]
            for index, slot in enumerate(samples):
                self.coverage.sample(
                    "ownership_invariants",
                    {
                        "round_index": round_index,
                        "slot_boundary": slot,
                        "wrap_event": wrap_event if index == 0 else 0,
                        "delivery_unique": unique_ok,
                        "in_flight_duplicate": in_flight_dup,
                    },
                )

    def finish(self) -> dict[str, Any]:
        if self.failed:
            raise CheckerError(f"checker recorded {self.failed} failure(s)")
        if not (self.offered == self.accepted == self.completed):
            raise CheckerError(
                "unbalanced cycle obligations: "
                f"offered={self.offered}, accepted={self.accepted}, "
                f"completed={self.completed}, outstanding={self.offered - self.completed}"
            )
        stable = self.stable_scoreboard.status
        response = self.response_scoreboard.status
        if stable.failed or response.failed:
            raise CheckerError("scoreboard failure present at finish")
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "outstanding": 0,
            "stable_checks": stable.checked,
            "response_checks": response.checked,
            "stable_passed": stable.passed,
            "response_passed": response.passed,
        }
