"""BitMapFreeList_3 transaction environment wired to the real native DUT.

Responsibilities
----------------
* bind real ports once through `env.bundle` with unique ownership (claim);
* own one Toffee `Execution` containing the single input `Driver`, two
  relevant-channel `SamplingMonitor` instances (DriveStable pre-edge and
  RisingEdge post-edge) and the formal coverage groups;
* consume each beat pair once: compare with the independent checker/ledger,
  then sample functional coverage through `BitMapFreeListCoverage.sample_*`;
* expose transaction-level methods (`reset`, `step`, `idle`, `allocate`,
  `release`, `finish`) so tests never touch raw pins or private model state.

Transaction phase semantics
---------------------------
* Request emission: `CycleRequest` carries the exact `reset`, `io_freeBitmap`
  and `io_allocateCount` values driven before one rising edge.  All fields are
  required and validated against the legal domain before the driver emits
  them; rejected requests do not consume a clock edge.
* Acceptance/sampling edge: the DUT has no handshake; every request input is
  sampled unconditionally on the next `clock` rising edge.
* Response observation: `BeatResult.response_before_edge` is the stable
  pre-edge valid-prefix output; `response_after_edge` is the next-beat output
  observed after the same edge.  Only `canAllocate_rank=1` offers are exposed
  in these views; rank=0 slot outputs are don't-care and never compared.
* Completion/settlement: `env.outstanding` exposes held slots, pending
  releases and beat counts; `finish()` verifies beat conservation and
  optional obligations without resetting, emitting beats or advancing time.

No raw `Step` is issued while an Execution owns the clock; only Toffee
triggers/ClockCycles drive advancement.  `finish()` only verifies completion
of observed beats and never resets or generates extra transactions.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import CombStable, Execution

from checker import BeatResult, BitMapFreeListChecker, CheckerError, IncompleteBeatError
from coverage import BitMapFreeListCoverage, _sample_group, bind_port_observation
from env.bundle import DUTPortBundle, PortClaimRegistry, bind_dut_ports
from env.driver import BitMapFreeListDriver
from env.monitor import build_post_edge_monitor, build_stable_monitor
from model import IllegalInputError
from transactions import (
    ALL_SLOT_MASK,
    SLOT_COUNT,
    WINDOW_SIZE,
    BeatSnapshot,
    CycleRequest,
    TransactionError,
    coerce_request,
)


class _CanAllocateAggregate:
    """Read-only 3-bit view combining the real io_canAllocate_0..2 pins."""

    def __init__(self, bits: Iterable[Any]) -> None:
        self._bits = tuple(bits)
        if len(self._bits) != 3:
            raise ValueError("io_canAllocate aggregation requires exactly 3 pins")

    def W(self) -> int:
        return 3

    def U(self) -> int:
        value = 0
        for rank, bit in enumerate(self._bits):
            getter = getattr(bit, "U", None)
            raw = int(getter()) if callable(getter) else int(bit)
            value |= (raw & 1) << rank
        return value

    def IsOutIO(self) -> bool:
        return True


class BitMapFreeListEnv:
    """Real-DUT transaction environment and fixture-facing agent."""

    def __init__(
        self,
        dut: Any,
        backend: Any,
        *,
        checker: BitMapFreeListChecker | None = None,
        coverage_recorder: BitMapFreeListCoverage | None = None,
        claims: PortClaimRegistry | None = None,
    ) -> None:
        self.dut = dut
        self.backend = backend
        self.bundle: DUTPortBundle = bind_dut_ports(dut, claims=claims)
        self.clock = self.bundle.full["clock"]
        self.bundle.claim_control("xcomm.backend")
        self.driver = BitMapFreeListDriver(self.bundle, self.clock)
        self.bundle.claim_driver(self.driver.name)
        self.stable_monitor = build_stable_monitor(self.bundle)
        self.post_monitor = build_post_edge_monitor(self.bundle)
        self.bundle.claim_monitor("bitmap_freelist.monitor")
        self.bundle.assert_claims_complete()
        self.checker = checker if checker is not None else BitMapFreeListChecker()
        self.coverage = (
            coverage_recorder
            if coverage_recorder is not None
            else BitMapFreeListCoverage()
        )
        # Bound direct-signal coverage must use the Execution backend's own
        # XClock source (the pins are registered clock pins of that clock).
        self.port_coverage = bind_port_observation(
            self.backend.clock,
            self.bundle.full["allocate_count"],
            _CanAllocateAggregate(
                (
                    self.bundle.full["can_allocate_0"],
                    self.bundle.full["can_allocate_1"],
                    self.bundle.full["can_allocate_2"],
                )
            ),
        )
        self.order_observation = self.coverage.build_order_observation_group()
        self._execution: Execution | None = None
        self._edges_sent = 0
        self._beats_consumed = 0
        self._last_result: BeatResult | None = None
        self._idle_streak = 0
        self._reset_awaiting_alloc = False
        self._old_held_outside_window: set[int] = set()
        self._release_observations: dict[int, dict[str, Any]] = {}
        self._congestion_episodes: list[dict[str, Any]] = []
        self._wrap_seen_slots: set[int] = set()
        self._prefetch_prev_allocate_count: int | None = None

    # -- resource lifecycle -------------------------------------------------
    async def __aenter__(self) -> "BitMapFreeListEnv":
        if self._execution is not None:
            raise RuntimeError("BitMapFreeListEnv cannot be entered twice")
        # Bound direct-signal group is Execution-owned; transaction groups use
        # the unique manual sample() path after comparison and stay unbound.
        groups = [self.port_coverage] if self.port_coverage is not None else []
        self._execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.stable_monitor, self.post_monitor],
            coverage=groups,
        )
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._execution = None
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        execution, self._execution = self._execution, None
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)

    @property
    def last_result(self) -> BeatResult | None:
        return self._last_result

    @property
    def held_slots(self) -> tuple[int, ...]:
        return tuple(sorted(self.checker.conservation.held))

    @property
    def outstanding(self) -> dict[str, Any]:
        """Public settlement view: held, pending releases and beat counts."""
        self._require_active()
        conservation = self.checker.conservation
        return {
            "held": tuple(sorted(conservation.held)),
            "pending_releases": tuple(sorted(conservation.pending_releases)),
            "must_be_zero": tuple(sorted(conservation.must_be_zero)),
            "edges_sent": self._edges_sent,
            "beats_consumed": self._beats_consumed,
            "beats_checked": self.checker.beats_checked,
        }

    def _require_active(self) -> Execution:
        if self._execution is None:
            raise RuntimeError(
                "BitMapFreeListEnv must be entered as an async context manager"
            )
        return self._execution

    def _sample_now(self, label: str) -> BeatSnapshot:
        tick = getattr(self.backend, "tick", None)
        phase = getattr(self.backend, "phase", None)
        return BeatSnapshot.from_bundle_value(
            self.bundle.sample(),
            tick=tick,
            phase=f"{label}:{phase}",
        )

    # -- reset --------------------------------------------------------------
    async def reset(self, *, hold_cycles: int = 0) -> BeatSnapshot:
        """Apply async reset, verify initial outputs, release and reset ledgers."""
        self._require_active()
        if not isinstance(hold_cycles, int) or isinstance(hold_cycles, bool) or hold_cycles < 0:
            raise ValueError("hold_cycles must be a non-negative integer")
        old_held = set(self.checker.conservation.held)
        self._old_held_outside_window = old_held - set(range(6))
        self._release_observations.clear()
        self._congestion_episodes.clear()
        self._wrap_seen_slots.clear()
        self._prefetch_prev_allocate_count = None
        self._idle_streak = 0
        self._reset_awaiting_alloc = False

        high = CycleRequest(free_bitmap=ALL_SLOT_MASK, allocate_count=0, reset=1)
        self.driver.drive_only(high)
        await CombStable()
        asserted = self._sample_now("reset_asserted")
        self.checker.check_reset_asserted(asserted)
        self._sample_reset_coverage(asserted, "asserted_initial")

        for _ in range(hold_cycles):
            await self._send_and_consume(high)

        low = CycleRequest(free_bitmap=ALL_SLOT_MASK, allocate_count=0, reset=0)
        self.driver.drive_only(low)
        await CombStable()
        released = self._sample_now("reset_released")
        self.checker.check_reset_released(released)
        self._sample_reset_coverage(released, "released_first_beat")
        self._reset_awaiting_alloc = True
        return released

    # -- core beat path -----------------------------------------------------
    async def step(
        self,
        *,
        free_bitmap: int | None = None,
        allocate_count: int | None = None,
        reset: int | None = None,
        request: CycleRequest | Mapping[str, Any] | None = None,
    ) -> BeatResult:
        """Emit one request beat, sample its edge and observe both responses.

        `request` and explicit fields are mutually exclusive.  Every field is
        required when using explicit keywords; no missing field is defaulted.
        The request is validated before emission, so rejected requests do not
        consume a clock edge.  Tests never touch raw pins or advance time.
        """
        self._require_active()
        explicit = (free_bitmap, allocate_count, reset)
        if request is not None:
            if any(value is not None for value in explicit):
                raise TransactionError(
                    "step accepts either request or explicit fields, not both"
                )
            normalized = coerce_request(request)
        else:
            missing = [
                name
                for name, value in zip(
                    ("free_bitmap", "allocate_count", "reset"), explicit
                )
                if value is None
            ]
            if missing:
                raise TransactionError(
                    "step requires all request fields: missing=" + str(missing)
                )
            normalized = CycleRequest(
                free_bitmap=free_bitmap,
                allocate_count=allocate_count,
                reset=reset,
            )
        return await self._send_and_consume(normalized)

    def _validate_request_domain(self, request: CycleRequest) -> None:
        """Reject state-dependent illegal requests before any clock edge."""
        if request.reset:
            if request.allocate_count != 0:
                raise IllegalInputError(
                    "reset beat must use allocate_count=0; reset period must not "
                    "drive allocation or release"
                )
            if request.free_bitmap != ALL_SLOT_MASK:
                raise IllegalInputError(
                    "reset beat must use legal initial free_bitmap=0xffff, got "
                    f"0x{request.free_bitmap:04x}"
                )
            return
        if not self.checker.initialized:
            raise CheckerError(
                "DUT state is not initialized; call env.reset() before normal transactions"
            )
        prefix = self._current_prefix_count()
        if request.allocate_count > prefix:
            raise IllegalInputError(
                f"allocate_count={request.allocate_count} exceeds current valid "
                f"prefix {prefix}"
            )
        conservation = self.checker.conservation
        required_free = ALL_SLOT_MASK & ~conservation.held_mask
        missing_bits = required_free & ~request.free_bitmap
        if missing_bits:
            bad_slots = [
                slot for slot in range(SLOT_COUNT) if (missing_bits >> slot) & 1
            ]
            raise IllegalInputError(
                f"illegal free_bitmap: non-held slots {bad_slots} have bit 0; "
                f"held={sorted(conservation.held)}, "
                f"free_bitmap=0x{request.free_bitmap:04x}"
            )
        for slot in sorted(conservation.must_be_zero):
            if slot in conservation.held and ((request.free_bitmap >> slot) & 1):
                raise IllegalInputError(
                    f"slot {slot} allocated on previous beat still has "
                    "free_bitmap=1; caller must drive 0 on the next beat to "
                    "avoid duplicate reclaim"
                )

    async def _send_and_consume(self, request: CycleRequest) -> BeatResult:
        self._validate_request_domain(request)
        await self.driver.send(request)
        self._edges_sent += 1
        stable_transfer = await self.stable_monitor.recv()
        post_transfer = await self.post_monitor.recv()
        pre = stable_transfer.value
        post = post_transfer.value
        if not isinstance(pre, BeatSnapshot) or not isinstance(post, BeatSnapshot):
            raise CheckerError(
                "monitor produced a non-BeatSnapshot value: "
                f"{type(pre).__name__}/{type(post).__name__}"
            )
        result = self.checker.consume_beat(pre, post)
        self._beats_consumed += 1
        self._last_result = result
        self._sample_beat_coverage(result)
        return result

    # -- transaction helpers ------------------------------------------------
    def _current_prefix_count(self) -> int:
        """Independent valid-prefix count from the model, not observed pins."""
        if not self.checker.initialized:
            raise CheckerError(
                "DUT state is not initialized; call env.reset() before normal transactions"
            )
        expected = self.checker.model.expected()
        return min(3, expected.window_count)

    def _check_allocate_count(self, allocate_count: int) -> None:
        if not isinstance(allocate_count, int) or isinstance(allocate_count, bool):
            raise IllegalInputError("allocate_count must be an integer")
        if allocate_count < 0 or allocate_count > 3:
            raise IllegalInputError("allocate_count must be in 0..3")
        prefix = self._current_prefix_count()
        if allocate_count > prefix:
            raise IllegalInputError(
                f"allocate_count={allocate_count} exceeds current valid prefix {prefix}"
            )

    async def idle(self) -> BeatResult:
        """Legal allocateCount=0 beat holding the current legal freeBitmap."""
        free = self.checker.conservation.legal_free_bitmap()
        return await self.step(free_bitmap=free, allocate_count=0, reset=0)

    async def allocate(self, count: int = 1) -> BeatResult:
        """Legal allocation beat using the current held/ownership ledger."""
        self._check_allocate_count(count)
        free = self.checker.conservation.legal_free_bitmap()
        return await self.step(free_bitmap=free, allocate_count=count, reset=0)

    async def release(
        self, slots: Iterable[int], *, allocate_count: int = 0
    ) -> BeatResult:
        """Legal beat releasing held slots (bit 0->1) with optional allocation."""
        self._check_allocate_count(allocate_count)
        slot_list = [int(slot) for slot in slots]
        if len(slot_list) != len(set(slot_list)):
            raise IllegalInputError(f"duplicate release slots: {slot_list}")
        for slot in slot_list:
            if slot < 0 or slot >= SLOT_COUNT:
                raise IllegalInputError(
                    f"release slot {slot} outside legal range 0..{SLOT_COUNT - 1}"
                )
        free = self.checker.conservation.legal_free_bitmap(slot_list)
        return await self.step(
            free_bitmap=free, allocate_count=allocate_count, reset=0
        )

    # -- completion ---------------------------------------------------------
    async def finish(
        self,
        *,
        require_released_returned: bool = False,
        require_no_held: bool = False,
    ) -> dict[str, Any]:
        """Check beat conservation and settlement; never reset or add beats.

        Never resets the DUT, emits a beat or advances the clock.  It only
        verifies the observed history and exposes outstanding obligations.
        """
        self._require_active()
        if self._edges_sent != self._beats_consumed:
            raise IncompleteBeatError(
                f"sent {self._edges_sent} edges but consumed {self._beats_consumed} beats"
            )
        outstanding = self.outstanding
        summary = self.checker.finish(
            require_released_returned=require_released_returned
        )
        if require_no_held and outstanding["held"]:
            raise IncompleteBeatError(
                "held slots remain unsettled: " + str(outstanding["held"])
            )
        summary["edges_sent"] = self._edges_sent
        summary["beats_consumed"] = self._beats_consumed
        summary["outstanding"] = outstanding
        return summary

    # -- coverage (unique consumption path) ---------------------------------
    def _sample_reset_coverage(
        self, snapshot: BeatSnapshot, reset_phase: str
    ) -> None:
        old_owner_reappeared = any(
            slot in snapshot.valid_offers for slot in self._old_held_outside_window
        )
        self.coverage.sample_reset(
            reset_phase=reset_phase,
            can_allocate=snapshot.can_allocate,
            slots=snapshot.valid_offers,
            old_owner_reappeared=old_owner_reappeared,
        )
        if not old_owner_reappeared:
            self._old_held_outside_window.clear()

    def _sample_order_observation(self, result: BeatResult) -> None:
        released_count = len(result.conservation_pre.released) if result.conservation_pre else 0
        ambiguous = bool(result.effect and result.effect.order_ambiguous)
        if released_count > 1 or ambiguous:
            _sample_group(
                self.order_observation,
                {
                    "order_contract_status": 0,
                    "observed_return_request_size": 1 if released_count > 1 or ambiguous else 0,
                },
            )

    def _sample_beat_coverage(self, result: BeatResult) -> None:
        if result.reset_beat:
            return
        pre = result.pre
        effect = result.effect
        conservation_pre = result.conservation_pre
        conservation_effect = result.conservation_effect
        if conservation_pre is None or conservation_effect is None:
            return

        # alloc_delivery: every legal, independently checked beat.
        self.coverage.sample_alloc(
            allocate_count=pre.allocate_count,
            can_allocate=pre.can_allocate,
            offered_slots=pre.valid_offers,
        )

        if self._reset_awaiting_alloc and pre.allocate_count > 0:
            self.coverage.sample_reset(
                reset_phase="post_release_alloc",
                can_allocate=pre.can_allocate,
                slots=pre.valid_offers,
                old_owner_reappeared=False,
            )
            self._reset_awaiting_alloc = False

        # return visibility tracking from real offer/consume history
        visibility_updates: list[dict[str, Any]] = []
        for slot in list(self._release_observations):
            rec = self._release_observations[slot]
            if rec.get("visibility") is None and slot in pre.valid_offers:
                next_cycle = result.beat_index == rec["release_beat_index"] + 1
                visibility = (
                    "first_offered_next_cycle" if next_cycle else "offered_after_wait"
                )
                rec["visibility"] = visibility
                visibility_updates.append(rec)
                self.coverage.sample_return(
                    window_state=rec["window_state"],
                    visibility=visibility,
                    released_count=rec["released_count"],
                    reuse_count=0,
                )
        for slot in conservation_effect.returned_from_release:
            rec = self._release_observations.pop(slot, None)
            if rec is not None:
                visibility = rec.get("visibility")
                if visibility is None:
                    next_cycle = result.beat_index == rec["release_beat_index"] + 1
                    visibility = (
                        "first_offered_next_cycle" if next_cycle else "offered_after_wait"
                    )
                    rec["visibility"] = visibility
                    visibility_updates.append(rec)
                self.coverage.sample_return(
                    window_state=rec["window_state"],
                    visibility=visibility,
                    released_count=rec["released_count"],
                    reuse_count=1,
                )

        if conservation_pre.released:
            released = conservation_pre.released
            window_state = (
                "has_space"
                if effect is not None and effect.capacity > 0
                else "window_full_wait"
            )
            self.coverage.sample_return(
                window_state=window_state,
                visibility="not_offered_same_cycle",
                released_count=len(released),
                reuse_count=0,
            )
            for slot in released:
                self._release_observations[slot] = {
                    "release_beat_index": result.beat_index,
                    "window_state": window_state,
                    "released_count": len(released),
                    "visibility": None,
                }

        self._update_capacity_coverage(result, visibility_updates)

        # idle_hold: allocateCount=0 beat with no new refill
        if (
            pre.allocate_count == 0
            and effect is not None
            and not effect.order_ambiguous
            and effect.refill_count == 0
        ):
            self._idle_streak += 1
            pre_count = effect.pre_window_count
            if pre_count == 6:
                prestate = "full_window"
            elif pre_count == 0:
                prestate = "exhausted"
            else:
                prestate = "partial_no_refill"
            self.coverage.sample_idle(
                prestate=prestate,
                hold_cycles=self._idle_streak,
                can_allocate=pre.can_allocate,
                offers=pre.allocate_slots,
                output_preserved=pre.output_view() == result.post.output_view(),
            )
        else:
            self._idle_streak = 0

        self._update_congestion_coverage(result)
        self._update_overlap_coverage(result)
        self._update_wrap_coverage(result)
        self._update_prefetch_coverage(result, visibility_updates)

        self._sample_order_observation(result)

    # -- derived functional coverage groups --------------------------------
    def _update_capacity_coverage(
        self, result: BeatResult, visibility_updates: list[dict[str, Any]]
    ) -> None:
        pre = result.pre
        effect = result.effect
        if effect is None:
            return
        pre_count = effect.pre_window_count
        phase: str | None = None
        visibility: str | None = None
        if effect.refill_count > 0 and pre_count == 0:
            phase = "recover_after_exhausted"
            visibility = "next_cycle_visible"
        elif effect.refill_count > 0 and 0 < pre_count < 3:
            phase = "recover_when_lt3"
            visibility = "next_cycle_visible"
        elif pre.allocate_count > 0:
            phase = "drain"
        if phase is not None:
            self.coverage.sample_capacity(
                can_allocate=pre.can_allocate,
                remaining_window_count=pre_count,
                phase=phase,
                recovery_visibility=visibility,
                rank0_dontcare_observed=pre.prefix_count < 3,
                drain_remaining_window_count=effect.post_window_count,
            )
        if any(
            rec.get("window_state") == "window_full_wait"
            and rec.get("visibility") == "offered_after_wait"
            for rec in visibility_updates
        ):
            self.coverage.sample_capacity(
                can_allocate=pre.can_allocate,
                remaining_window_count=pre_count,
                phase=None,
                recovery_visibility="delayed_until_space",
                rank0_dontcare_observed=pre.prefix_count < 3,
            )

    def _update_overlap_coverage(self, result: BeatResult) -> None:
        pre = result.pre
        effect = result.effect
        conservation_pre = result.conservation_pre
        conservation_effect = result.conservation_effect
        if (
            effect is None
            or conservation_pre is None
            or conservation_effect is None
            or pre.allocate_count <= 0
            or not conservation_pre.released
        ):
            return
        released = set(conservation_pre.released)
        consumed = set(conservation_pre.consumed)
        if released & consumed:
            return
        pre_count = effect.pre_window_count
        window_state = "near_full" if pre_count >= 5 else "empty_or_low"
        conserved = (
            conservation_effect.held_after
            == ((conservation_pre.held_before - released) | consumed)
            and len(conservation_effect.held_after)
            == len(conservation_pre.held_before) - len(released) + len(consumed)
        )
        disjoint_and_conserved = (
            not (consumed & released)
            and not (effect.allocated_mask & effect.refill_mask)
            and conserved
        )
        capacity_basis = (
            effect.capacity == max(0, WINDOW_SIZE - pre_count)
            and effect.refill_count <= effect.capacity
            and effect.refill_count <= 3
            and effect.post_window_count
            == pre_count - pre.allocate_count + effect.refill_count
        )
        self.coverage.sample_overlap(
            kind="alloc_plus_new_release",
            allocate_count=pre.allocate_count,
            window_state=window_state,
            disjoint_and_conserved=disjoint_and_conserved,
            capacity_used_pre_edge_window_count=capacity_basis,
            other_new_release_present=bool(released),
        )
        reserved_bitmap_guard = all(
            ((pre.free_bitmap >> slot) & 1) == 1 for slot in consumed
        )
        if reserved_bitmap_guard:
            self.coverage.sample_overlap(
                kind="reserved_guard_same_cycle",
                allocate_count=pre.allocate_count,
                window_state=window_state,
                disjoint_and_conserved=disjoint_and_conserved,
                capacity_used_pre_edge_window_count=capacity_basis,
                other_new_release_present=True,
            )

    def _update_wrap_coverage(self, result: BeatResult) -> None:
        pre = result.pre
        effect = result.effect
        conservation_pre = result.conservation_pre
        conservation_effect = result.conservation_effect
        if effect is None or conservation_pre is None or conservation_effect is None:
            return
        alloc_count = pre.allocate_count
        refill_count = effect.refill_count
        pre_head = effect.pre_head_ptr
        pre_tail = effect.pre_tail_ptr
        head_cross = alloc_count > 0 and pre_head + alloc_count >= WINDOW_SIZE
        tail_cross = refill_count > 0 and pre_tail + refill_count >= WINDOW_SIZE
        head_event: str | None = None
        tail_event: str | None = None
        if head_cross:
            head_event = (
                "head_wrap_5_to_0"
                if pre_head == WINDOW_SIZE - 1 and alloc_count == 1
                else "batch_cross_boundary"
            )
        if tail_cross:
            tail_event = (
                "tail_wrap_5_to_0"
                if pre_tail == WINDOW_SIZE - 1 and refill_count == 1
                else "batch_cross_boundary"
            )
        if head_event is not None and tail_event is not None:
            if (
                head_event == "batch_cross_boundary"
                or tail_event == "batch_cross_boundary"
            ):
                event = "batch_cross_boundary"
            else:
                event = head_event
        elif head_event is not None:
            event = head_event
        elif tail_event is not None:
            event = tail_event
        else:
            event = "no_wrap"
        if alloc_count > 0:
            advance = alloc_count
        elif refill_count > 0:
            advance = refill_count
        else:
            advance = 0
        wrap_with_batch = (head_cross and alloc_count >= 2) or (
            tail_cross and refill_count >= 2
        )
        consumed = list(conservation_pre.consumed)
        transition = False
        for slot in consumed:
            if slot == 0 and 15 in self._wrap_seen_slots:
                transition = True
            self._wrap_seen_slots.add(slot)
        self.coverage.sample_wrap(
            window_ptr_event=event,
            advance_size=advance,
            allocated_slots=consumed,
            pool_round=1,
            slot_allocation_counts=conservation_effect.allocation_counts_after,
            pool_wrap_transition=transition,
            wrap_with_2_or_3_advance=wrap_with_batch,
        )

    def _update_congestion_coverage(self, result: BeatResult) -> None:
        effect = result.effect
        conservation_pre = result.conservation_pre
        conservation_effect = result.conservation_effect
        if (
            effect is None
            or conservation_pre is None
            or conservation_effect is None
        ):
            return
        returned_now = set(conservation_effect.returned_from_release)
        for episode in list(self._congestion_episodes):
            if result.beat_index > episode["start_beat"] and effect.refill_count > 0:
                episode["refill_beats"] += 1
            for slot in returned_now:
                if slot in episode["slots"]:
                    episode["returns"][slot] = episode["returns"].get(slot, 0) + 1
            if all(episode["returns"].get(slot, 0) >= 1 for slot in episode["slots"]):
                all_once = all(
                    episode["returns"].get(slot, 0) == 1
                    for slot in episode["slots"]
                )
                self.coverage.sample_congestion(
                    bound_class=episode["bound"],
                    released_count=episode["released_count"],
                    drained_cycles=max(1, episode["refill_beats"]),
                    all_released_returned_once=all_once,
                )
                self._congestion_episodes.remove(episode)
        released = conservation_pre.released
        if released and len(released) > effect.refill_count:
            released_set = set(released)
            capacity = effect.capacity
            candidate_count = effect.candidate_count
            if capacity >= 3 and candidate_count > 3:
                bound = "exceeds_refill_width"
            elif capacity < 3 and candidate_count > capacity:
                bound = "limited_by_window_space"
            elif candidate_count > 3:
                bound = "exceeds_refill_width"
            else:
                bound = "limited_by_window_space"
            self._congestion_episodes.append(
                {
                    "slots": released_set,
                    "released_count": len(released),
                    "bound": bound,
                    "refill_beats": 1 if effect.refill_count > 0 else 0,
                    "start_beat": result.beat_index,
                    "returns": {},
                }
            )

    def _update_prefetch_coverage(
        self, result: BeatResult, visibility_updates: list[dict[str, Any]]
    ) -> None:
        pre = result.pre
        effect = result.effect
        conservation_pre = result.conservation_pre
        if effect is None or conservation_pre is None:
            return
        phase: str | None = None
        visibility_result: str | None = None
        first_next = any(
            rec.get("visibility") == "first_offered_next_cycle"
            for rec in visibility_updates
        )
        after_wait = any(
            rec.get("visibility") == "offered_after_wait"
            for rec in visibility_updates
        )
        released = conservation_pre.released
        if effect.pre_window_count == 0 and effect.refill_count > 0:
            phase = "window_empty_recovery"
            visibility_result = "empty_recovery_no_stale"
        elif first_next:
            phase = "release_next_cycle_visible"
            visibility_result = "new_return_earliest_next_cycle"
        elif after_wait:
            phase = "release_multi_cycle_wait"
            visibility_result = "new_return_not_same_cycle"
        elif released and all(slot not in pre.valid_offers for slot in released):
            if effect.capacity == 0:
                phase = "release_multi_cycle_wait"
            else:
                phase = "release_next_cycle_visible"
            visibility_result = "new_return_not_same_cycle"
        if phase is None:
            prev = self._prefetch_prev_allocate_count
            if pre.allocate_count == 3 and prev in (1, 2):
                phase = "partial_then_full_batch"
            elif pre.allocate_count == 3 and prev == 3:
                phase = "continuous_full_width"
        self.coverage.sample_prefetch(
            phase=phase,
            can_allocate=pre.can_allocate,
            offers=pre.allocate_slots,
            visibility_result=visibility_result,
            rank0_dontcare_observed=pre.prefix_count < 3,
        )
        self._prefetch_prev_allocate_count = pre.allocate_count
