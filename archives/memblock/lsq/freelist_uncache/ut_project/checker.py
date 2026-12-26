"""Independent per-beat comparison and obligation checker for BitMapFreeList_3.

Each clock beat is consumed once from immutable monitor snapshots:

1. validate snapshot structure and compare pre-edge valid-prefix offers with
   the independent window ledger (Toffee Scoreboard direct comparison);
2. validate legal input domain and ownership/identity side effects with the
   independent conservation ledger;
3. apply the independent model transition from observed inputs;
4. compare post-edge outputs with the updated independent ledger;
5. update ownership/release obligations.

`io_canAllocate_rank=0` values are excluded through `BeatSnapshot.valid_offers`.
The comparison view compares `canAllocate` and exact known head offers; when
FL-ORDER reclaim ordering is open, only ranks covered by the known head prefix
are compared for slot identity while valid-prefix/identity/conservation checks
remain active.  DUT internal registers are never read.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any

from toffee import CheckContext, Scoreboard, ScoreboardMode

from model import (
    BeatEffect,
    ConservationEffect,
    ConservationLedger,
    ConservationPre,
    FreeListWindowModel,
    ModelExpectation,
)
from transactions import BeatSnapshot, SLOT_COUNT

INITIAL_CAN_ALLOCATE = 7
INITIAL_OFFERS = (0, 1, 2)


class CheckerError(AssertionError):
    """Base checker failure reported to pytest."""


class SnapshotStructureError(CheckerError):
    """Observed output structure violates the interface invariant."""


class BeatSynchronizationError(CheckerError):
    """Pre-edge and post-edge snapshots do not describe one driven beat."""


class IncompleteBeatError(CheckerError):
    """A beat/obligation was not fully observed or settled."""


@dataclass(frozen=True)
class BeatResult:
    """Immutable record of one consumed beat from the unique snapshot path."""

    beat_index: int
    pre: BeatSnapshot
    post: BeatSnapshot
    expected_pre: ModelExpectation | None
    expected_post: ModelExpectation | None
    effect: BeatEffect | None
    conservation_pre: ConservationPre | None
    conservation_effect: ConservationEffect | None
    reset_beat: bool
    order_known_before: bool
    order_known_after: bool

    @property
    def has_release(self) -> bool:
        return bool(self.conservation_pre and self.conservation_pre.released)

    @property
    def sampled_input(self) -> dict[str, int]:
        """Input beat actually sampled on this rising edge."""
        return self.pre.input_view()

    @property
    def response_before_edge(self) -> dict[str, Any]:
        """Stable pre-edge valid-prefix response observed before sampling."""
        return self.pre.output_view()

    @property
    def response_after_edge(self) -> dict[str, Any]:
        """Next-beat valid-prefix response observed after the same edge."""
        return self.post.output_view()

    @property
    def consumed_slots(self) -> tuple[int, ...]:
        """Slots confirmed by allocateCount on this beat (within prefix)."""
        if self.conservation_pre is None:
            return ()
        return self.conservation_pre.consumed

    @property
    def released_slots(self) -> tuple[int, ...]:
        """Held slots released through freeBitmap on this beat."""
        if self.conservation_pre is None:
            return ()
        return self.conservation_pre.released


class BitMapFreeListChecker:
    """Consume real snapshots and check against independent ledgers."""

    def __init__(self, name: str = "BitMapFreeList_3.checker") -> None:
        self.name = name
        self.model = FreeListWindowModel()
        self.conservation = ConservationLedger()
        self.pre_scoreboard = Scoreboard(f"{name}.pre")
        self.post_scoreboard = Scoreboard(f"{name}.post")
        self.reset_scoreboard = Scoreboard(f"{name}.reset")
        self.initialized = False
        self.beats_checked = 0
        self.reset_checks = 0
        self._history: deque[BeatResult] = deque(maxlen=256)

    @property
    def history(self) -> tuple[BeatResult, ...]:
        return tuple(self._history)

    @property
    def last_result(self) -> BeatResult | None:
        return self._history[-1] if self._history else None

    @property
    def order_known(self) -> bool:
        return self.model.order_known

    def reset_state(self) -> None:
        """Reset independent ledgers to the documented initial state."""
        self.model.reset()
        self.conservation.reset()
        self.initialized = True

    def validate_output_structure(self, snapshot: BeatSnapshot, phase: str) -> None:
        if not snapshot.is_contiguous_prefix:
            raise SnapshotStructureError(
                f"{phase}: canAllocate={snapshot.can_allocate} is not a contiguous "
                "prefix from bit0"
            )
        offers = snapshot.valid_offers
        if len(set(offers)) != len(offers):
            raise SnapshotStructureError(
                f"{phase}: duplicate valid offer slot identities: {offers}"
            )
        for slot in offers:
            if slot < 0 or slot >= SLOT_COUNT:
                raise SnapshotStructureError(
                    f"{phase}: offer slot {slot} outside 0..{SLOT_COUNT - 1}"
                )

    def _check_reset_view(self, snapshot: BeatSnapshot, *, phase: str) -> None:
        self.validate_output_structure(snapshot, phase)
        expected = {
            "can_allocate": INITIAL_CAN_ALLOCATE,
            "valid_offers": list(INITIAL_OFFERS),
        }
        actual = snapshot.output_view()
        context = CheckContext(self.reset_scoreboard.name, ScoreboardMode.DIRECT, request=phase)
        self.reset_scoreboard.check(expected=expected, actual=actual, context=context)

    def check_reset_asserted(self, snapshot: BeatSnapshot) -> None:
        """Check async reset outputs and initialize the independent ledgers."""
        self._check_reset_view(snapshot, phase="reset.asserted")
        self.reset_state()
        self.reset_checks += 1

    def check_reset_released(self, snapshot: BeatSnapshot) -> None:
        """Check the released reset beat still exposes the initial window."""
        self._check_reset_view(snapshot, phase="reset.released")
        if not self.initialized:
            self.reset_state()
        self.reset_checks += 1

    def _compare_with_ledger(
        self,
        scoreboard: Scoreboard,
        expectation: ModelExpectation,
        snapshot: BeatSnapshot,
        *,
        phase: str,
    ) -> None:
        context = CheckContext(scoreboard.name, ScoreboardMode.DIRECT, request=snapshot)
        scoreboard.check(
            expected=expectation.expected_view(),
            actual=expectation.actual_view(snapshot),
            context=context,
        )

    def consume_beat(
        self, pre: BeatSnapshot, post: BeatSnapshot
    ) -> BeatResult:
        """Consume one DriveStable pre-edge snapshot and its RisingEdge post snapshot."""
        self.validate_output_structure(pre, "pre")
        self.validate_output_structure(post, "post")
        if pre.input_view() != post.input_view():
            raise BeatSynchronizationError(
                "input snapshot changed between DriveStable and RisingEdge: "
                f"pre={pre.input_view()}, post={post.input_view()}"
            )
        if pre.tick is not None and post.tick is not None and post.tick <= pre.tick:
            raise BeatSynchronizationError(
                f"post tick {post.tick} does not follow pre tick {pre.tick}"
            )
        index = self.beats_checked
        reset_expectation = ModelExpectation(
            can_allocate=INITIAL_CAN_ALLOCATE,
            known_offers=INITIAL_OFFERS,
            known_offer_count=3,
            window_count=6,
            unknown_count=0,
        )

        if pre.reset:
            self._check_reset_view(pre, phase=f"beat[{index}].pre.reset")
            self._check_reset_view(post, phase=f"beat[{index}].post.reset")
            self.reset_state()
            result = BeatResult(
                beat_index=index,
                pre=pre,
                post=post,
                expected_pre=reset_expectation,
                expected_post=reset_expectation,
                effect=None,
                conservation_pre=None,
                conservation_effect=None,
                reset_beat=True,
                order_known_before=True,
                order_known_after=True,
            )
            self.beats_checked += 1
            self._history.append(result)
            return result

        if not self.initialized:
            raise CheckerError(
                "DUT state is not initialized; call env.reset() before normal transactions"
            )

        order_known_before = self.model.order_known
        expected_pre = self.model.expected()
        self._compare_with_ledger(
            self.pre_scoreboard, expected_pre, pre, phase="pre"
        )

        conservation_pre = self.conservation.check_pre(pre)
        effect = self.model.apply_beat(pre.free_bitmap, pre.allocate_count)
        conservation_effect = self.conservation.apply_beat(pre, conservation_pre)

        expected_post = self.model.expected()
        self._compare_with_ledger(
            self.post_scoreboard, expected_post, post, phase="post"
        )

        result = BeatResult(
            beat_index=index,
            pre=pre,
            post=post,
            expected_pre=expected_pre,
            expected_post=expected_post,
            effect=effect,
            conservation_pre=conservation_pre,
            conservation_effect=conservation_effect,
            reset_beat=False,
            order_known_before=order_known_before,
            order_known_after=self.model.order_known,
        )
        self.beats_checked += 1
        self._history.append(result)
        return result

    def finish(
        self, *, require_released_returned: bool = False
    ) -> dict[str, Any]:
        """Verify checker completion obligations without mutating the DUT."""
        if not self.initialized:
            raise IncompleteBeatError(
                "no initialized reset was observed before finish()"
            )
        pending = tuple(sorted(self.conservation.pending_releases))
        if require_released_returned and pending:
            raise IncompleteBeatError(
                "released slots have not been returned/reallocated: " + str(pending)
            )
        return {
            "beats_checked": self.beats_checked,
            "reset_checks": self.reset_checks,
            "order_known": self.order_known,
            "order_unknown_reason": self.model.order_unknown_reason,
            "held": tuple(sorted(self.conservation.held)),
            "pending_releases": pending,
            "pre_checked": self.pre_scoreboard.status.checked,
            "pre_passed": self.pre_scoreboard.status.passed,
            "post_checked": self.post_scoreboard.status.checked,
            "post_passed": self.post_scoreboard.status.passed,
            "reset_checked": self.reset_scoreboard.status.checked,
            "reset_passed": self.reset_scoreboard.status.passed,
            "model": self.model.debug_state(),
            "conservation": self.conservation.debug_state(),
        }
