"""Single-consumption monitor/checker for UnalignQueue.

The checker consumes the immutable DriveStable `CycleSnapshot` stream from one
`toffee.SamplingMonitor`.  It never calls `monitor.recv()` from a second place:

* compares every channel of the same cycle against the independent oracle
  `UnalignQueueModel` (Toffee `Scoreboard.check` direct mode);
* updates the per-UID ledger once per rising edge in contract order
  (head consume, redirect suffix cancel, accept append, or reset abort);
* publishes the observed head-consumption stream and per-UID state for the env
  agent API (first valid response, never a poll-until-equals-expected search);
* samples `UnalignQueueCoverage` only after the comparison of that same
  snapshot succeeded.

First failure priority: once a comparison or legal-domain error happens it is
stored, all API waiters are woken immediately, and later snapshots are drained
without replacing or masking the original failure.
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import replace
from typing import Callable, Optional

from toffee import MonitorClosedError, Scoreboard

from .model import UnalignQueueModel
from .transactions import (
    ActiveEntry,
    ConsumeRecord,
    CycleEvents,
    CycleSnapshot,
    ExpectedOutputs,
    OfferRecord,
    RedirectRecord,
    ResetRecord,
    SqPtr,
    EnvTimeoutError,
)


def _sq_tuple(sq: SqPtr) -> tuple[int, int, int]:
    return (int(sq.first_flag), int(sq.second_flag), int(sq.value))


class UnalignQueueChecker:
    """Same-snapshot comparator, ledger updater and transaction event source."""

    def __init__(self, *, coverage=None) -> None:
        self.model = UnalignQueueModel()
        self.coverage = coverage
        self.control_board = Scoreboard("unalignqueue_control")
        self.head_board = Scoreboard("unalignqueue_head")
        self.forward0_board = Scoreboard("unalignqueue_forward0")
        self.forward1_board = Scoreboard("unalignqueue_forward1")
        self.paddr_low12_board = Scoreboard("unalignqueue_paddr_low12")

        self.cycle_index = 0
        self.last_snapshot_seq = 0
        self.cycle_events: list[CycleEvents] = []
        self.reset_records: list[ResetRecord] = []
        self.consume_queue: deque[ConsumeRecord] = deque()
        self.reset_count = 0

        self._failure: Optional[BaseException] = None
        self._failure_delivered = False
        self._change = asyncio.Event()

        # Coverage-helper history (all observed from the same approved path).
        self._prev_snapshot: Optional[CycleSnapshot] = None
        self._prev_consumed = False
        self._prev_redirect = False
        self._hold_run = 0
        self._last_accepted_sq: Optional[SqPtr] = None
        self._reused_uids: set[int] = set()
        self._reset_aborted_seen = False
        self._last_reset_state = 0
        self._reset_identity_pending = False
        self._post_reset_uids: set[int] = set()

    # ------------------------------------------------------------------
    # Consumer loop and failure propagation
    # ------------------------------------------------------------------
    async def run(self, monitor) -> None:
        while True:
            try:
                transfer = await monitor.recv()
            except asyncio.CancelledError:
                raise
            except MonitorClosedError:
                return
            except BaseException as exc:
                if self._failure is None:
                    self._failure = exc
                    self._wake()
                return
            if self._failure is not None:
                # First error wins: keep draining so a later queue overflow
                # cannot mask the original mismatch / domain failure.
                continue
            try:
                self.process_snapshot(transfer.value)
            except asyncio.CancelledError:
                raise
            except BaseException as exc:
                if self._failure is None:
                    self._failure = exc
                self._wake()

    def _wake(self) -> None:
        event = self._change
        self._change = asyncio.Event()
        event.set()

    def raise_if_failed(self) -> None:
        if self._failure is not None:
            self._failure_delivered = True
            raise self._failure

    def has_unconsumed_failure(self) -> Optional[BaseException]:
        if self._failure is not None and not self._failure_delivered:
            self._failure_delivered = True
            return self._failure
        return None

    async def wait_next(self) -> None:
        event = self._change
        await event.wait()
        self.raise_if_failed()

    async def wait_until(
        self,
        predicate: Callable[[], bool],
        timeout_cycles: int,
        description: str,
    ) -> None:
        start = self.cycle_index
        while True:
            self.raise_if_failed()
            if predicate():
                return
            if self.cycle_index - start >= timeout_cycles:
                raise EnvTimeoutError(
                    f"cycle timeout after {timeout_cycles} cycles waiting for "
                    f"{description}; cycle={self.cycle_index}, "
                    f"obligations={self.model.obligations()}, "
                    f"rejected_attempts={self.model.rejected_attempt_count}"
                )
            await self.wait_next()

    async def wait_cycles(self, cycles: int, *, timeout_pad: int = 8) -> None:
        if cycles <= 0:
            return
        start = self.cycle_index
        await self.wait_until(
            lambda: self.cycle_index >= start + cycles,
            cycles + timeout_pad,
            f"{cycles} cycle(s)",
        )

    async def wait_accept(self, uid: int, timeout_cycles: int) -> None:
        self.raise_if_failed()
        await self.wait_until(
            lambda: self.model.accepted_cycle_for(uid) is not None
            or self._is_rejected_attempt(uid),
            timeout_cycles,
            f"acceptance of UID {uid}",
        )
        if self.model.accepted_cycle_for(uid) is None:
            raise EnvTimeoutError(
                f"UID {uid} was rejected for {timeout_cycles} cycles and not accepted; "
                f"obligations={self.model.obligations()}"
            )

    def _is_rejected_attempt(self, uid: int) -> bool:
        # Rejection is not a timeout-trigger; attempt() uses fixed cycles.
        return False

    async def wait_consume(self, timeout_cycles: int) -> ConsumeRecord:
        start = self.cycle_index
        while True:
            self.raise_if_failed()
            if self.consume_queue:
                return self.consume_queue.popleft()
            if self.cycle_index - start >= timeout_cycles:
                raise EnvTimeoutError(
                    f"no head consume within {timeout_cycles} cycles; "
                    f"cycle={self.cycle_index}, "
                    f"obligations={self.model.obligations()}"
                )
            await self.wait_next()

    def events_after(self, cycle: int) -> tuple[CycleEvents, ...]:
        return tuple(event for event in self.cycle_events if event.cycle > cycle)

    def redirect_events_after(self, cycle: int) -> tuple[RedirectRecord, ...]:
        result = []
        for event in self.cycle_events:
            if event.cycle > cycle and event.redirect is not None:
                result.append(event.redirect)
        return tuple(result)

    def accepted_cycle_for(self, uid: int) -> Optional[int]:
        return self.model.accepted_cycle_for(uid)

    def record_for(self, uid: int):
        return self.model.record_for(uid)

    def offer_records(self) -> tuple[OfferRecord, ...]:
        return self.model.offer_records()

    # ------------------------------------------------------------------
    # One snapshot: compare all channels, then update ledger and coverage
    # ------------------------------------------------------------------
    def process_snapshot(self, snapshot: CycleSnapshot) -> CycleEvents:
        if self._failure is not None:
            self.raise_if_failed()
        cycle = self.cycle_index + 1
        pre_queue = tuple(self.model.queue)
        expected = self.model.expected_outputs(snapshot)
        try:
            self._compare(snapshot, expected)
        except AssertionError as exc:
            raise AssertionError(
                f"cycle {cycle} tick {snapshot.tick}: {exc}"
            ) from exc
        events = replace(
            self.model.apply(snapshot, cycle), snapshot_seq=snapshot.seq
        )
        self.cycle_index = cycle
        self.last_snapshot_seq = snapshot.seq
        self.cycle_events.append(events)
        if events.reset is not None:
            self.reset_records.append(events.reset)
            self.reset_count += 1
        self.consume_queue.extend(events.consumed)
        if self.coverage is not None:
            self._sample_coverage(snapshot, expected, events, pre_queue)
        self._prev_snapshot = snapshot
        self._wake()
        return events

    def _compare(self, snapshot: CycleSnapshot, expected: ExpectedOutputs) -> None:
        expected_control = {
            "fromStaS1_0_ready": expected.fromStaS1_0_ready,
            "fromStaS1_1_ready": expected.fromStaS1_1_ready,
            "toDeqModule_valid": expected.toDeqModule_valid,
            "forwardValid_0": expected.forwardValid_0,
            "forwardValid_1": expected.forwardValid_1,
        }
        actual_control = {
            "fromStaS1_0_ready": snapshot.fromStaS1_0_ready,
            "fromStaS1_1_ready": snapshot.fromStaS1_1_ready,
            "toDeqModule_valid": snapshot.toDeqModule_valid,
            "forwardValid_0": snapshot.forwardValid_0,
            "forwardValid_1": snapshot.forwardValid_1,
        }
        self.control_board.check(
            expected=expected_control, actual=actual_control
        )

        # paddr low 12 bits are always zero on all paddr outputs (even invalid).
        self.paddr_low12_board.check(
            expected={"deq": 0, "forward0": 0, "forward1": 0},
            actual={
                "deq": snapshot.toDeqModule_paddr & 0xFFF,
                "forward0": snapshot.forwardEntries_0_paddr & 0xFFF,
                "forward1": snapshot.forwardEntries_1_paddr & 0xFFF,
            },
        )

        if expected.toDeqModule_valid:
            self.head_board.check(
                expected={
                    "paddr": expected.toDeqModule_paddr,
                    "sq": _sq_tuple(expected.toDeqModule_sq),
                },
                actual={
                    "paddr": snapshot.toDeqModule_paddr,
                    "sq": _sq_tuple(snapshot.toDeqModule_sq),
                },
            )
        if expected.forwardValid_0:
            self.forward0_board.check(
                expected={
                    "paddr": expected.forwardEntries_0_paddr,
                    "sq": _sq_tuple(expected.forwardEntries_0_sq),
                },
                actual={
                    "paddr": snapshot.forwardEntries_0_paddr,
                    "sq": _sq_tuple(snapshot.forwardEntries_0_sq),
                },
            )
        if expected.forwardValid_1:
            self.forward1_board.check(
                expected={
                    "paddr": expected.forwardEntries_1_paddr,
                    "sq": _sq_tuple(expected.forwardEntries_1_sq),
                },
                actual={
                    "paddr": snapshot.forwardEntries_1_paddr,
                    "sq": _sq_tuple(snapshot.forwardEntries_1_sq),
                },
            )

    # ------------------------------------------------------------------
    # Functional coverage sampling (single consumption path, after compare)
    # ------------------------------------------------------------------
    def _sample_coverage(
        self,
        snapshot: CycleSnapshot,
        expected: ExpectedOutputs,
        events: CycleEvents,
        pre_queue: tuple[ActiveEntry, ...],
    ) -> None:
        coverage = self.coverage
        occ_before = events.occupancy_before
        deq_fire = 1 if events.consumed else 0
        lane0_valid = snapshot.lane0.valid
        lane1_valid = snapshot.lane1.valid
        any_lane = bool(lane0_valid or lane1_valid)
        prev = self._prev_snapshot
        disabled_changed = False
        if prev is not None:
            if not lane0_valid:
                if (snapshot.lane0.sq != prev.lane0.sq
                        or snapshot.lane0.paddr != prev.lane0.paddr
                        or snapshot.lane0.valid != prev.lane0.valid):
                    disabled_changed = True
            if not lane1_valid:
                if (snapshot.lane1.sq != prev.lane1.sq
                        or snapshot.lane1.paddr != prev.lane1.paddr
                        or snapshot.lane1.valid != prev.lane1.valid):
                    disabled_changed = True

        if snapshot.reset:
            state_codes: list[int] = []
            if occ_before == 0:
                state_codes.append(0)
            else:
                if occ_before == 1:
                    state_codes.append(1)
                elif occ_before == 2:
                    state_codes.append(2)
                if snapshot.deq_ready == 0:
                    state_codes.append(3)
                if self.model.next_seq > 2:
                    state_codes.append(4)
            for state_code in state_codes:
                if events.reset_aborted:
                    coverage.sample_reset(state_code, 0)
                coverage.sample_reset(state_code, 1)
            self._last_reset_state = state_codes[-1] if state_codes else 0
            if events.reset_aborted:
                self._reset_aborted_seen = True
                self._reset_identity_pending = True
                # The asynchronous reset already cleared the old active slots
                # before this compared snapshot (forwardValid must be 0).
                coverage.sample_forward(0, 2, 2)
            else:
                self._reset_identity_pending = False
            self._prev_redirect = False
            self._hold_run = 0
            self._prev_consumed = False
            return

        if self._reset_identity_pending:
            # First compared cycle after an aborting reset: the cleared ledger
            # and forwardValid=0 confirmed no old identity is published.
            coverage.sample_reset(self._last_reset_state, 3)
            self._reset_identity_pending = False

        # C-ADMIT classification from the compared request/ready observation.
        sq_for_admit = snapshot.addr_ready_ptr
        if events.accepted:
            accepted = events.accepted[0]
            sq_for_admit = accepted.sq
            if lane0_valid and lane1_valid and snapshot.lane0.sq != snapshot.lane1.sq:
                admit_result = 5 + accepted.lane
            else:
                admit_result = accepted.lane
        elif any_lane:
            ptr = snapshot.addr_ready_ptr
            matching_lane = None
            for candidate in (snapshot.lane0, snapshot.lane1):
                if candidate.valid and candidate.sq == ptr:
                    matching_lane = candidate
                    break
            chosen_lane = (
                matching_lane
                if matching_lane is not None
                else (snapshot.lane0 if lane0_valid else snapshot.lane1)
            )
            sq_for_admit = chosen_lane.sq
            if matching_lane is not None:
                if snapshot.redirect_valid:
                    admit_result = 8
                elif occ_before == 2:
                    admit_result = 9
                else:
                    raise AssertionError(
                        "matched admission request was not accepted outside "
                        "redirect/full gating"
                    )
            elif chosen_lane.sq.first_flag != ptr.first_flag:
                admit_result = 2
            elif chosen_lane.sq.second_flag != ptr.second_flag:
                admit_result = 3
            elif chosen_lane.sq.value != ptr.value:
                admit_result = 4
            else:
                admit_result = 8 if snapshot.redirect_valid else 9
        else:
            admit_result = 7
        coverage.sample_admit(
            admit_result,
            sq_for_admit.first_flag,
            sq_for_admit.second_flag,
            sq_for_admit.value,
        )

        # C-CAPACITY.
        if events.accepted and occ_before == 0:
            coverage.sample_capacity(0, 0, deq_fire)
        elif events.accepted and occ_before == 1:
            event_code = 4 if self._prev_consumed else 1
            coverage.sample_capacity(event_code, 1, deq_fire)
        elif occ_before == 2 and any_lane and not snapshot.redirect_valid:
            coverage.sample_capacity(3 if deq_fire else 2, 2, deq_fire)
        elif occ_before == 0 and any_lane:
            coverage.sample_capacity(5, 0, deq_fire)
        elif occ_before == 0 and not any_lane:
            coverage.sample_capacity(6, 0, deq_fire)

        # C-ORDER.
        for accepted in events.accepted:
            slot = accepted.slot
            if accepted.uid and self.model.next_seq > 2:
                coverage.sample_order(5 + slot, slot)
            elif self._last_accepted_sq is not None:
                gap = (accepted.sq.code - self._last_accepted_sq.code) & 0xFF
                if gap > 1:
                    coverage.sample_order(1, slot)
                else:
                    coverage.sample_order(2, slot)
            else:
                coverage.sample_order(0, slot)
            self._last_accepted_sq = accepted.sq
        for consumed in events.consumed:
            coverage.sample_order(3, consumed.slot)
            if self.model.consumed_count >= 2:
                coverage.sample_order(7, consumed.slot)
            if self._prev_snapshot is not None and snapshot.deq_ready:
                coverage.sample_order(4, consumed.slot)

        # C-PAGE for compared valid head and forward slots.
        if expected.toDeqModule_valid and occ_before > 0:
            if events.consumed:
                head_uid = events.consumed[0].uid
                head_record = self.model.records.get(head_uid)
                head_input = events.consumed[0].input_paddr
                head_slot = events.consumed[0].slot
            elif pre_queue:
                head_input = pre_queue[0].input_paddr
                head_slot = pre_queue[0].slot
            else:
                head_input = None
                head_slot = 0
            if head_input is not None:
                coverage.sample_page(
                    expected.toDeqModule_paddr,
                    head_input & 0xFFF,
                    snapshot.toDeqModule_paddr & 0xFFF,
                    head_slot,
                )
        for slot in (0, 1):
            valid = (
                expected.forwardValid_0 if slot == 0 else expected.forwardValid_1
            )
            if not valid:
                continue
            entry = next((item for item in pre_queue if item.slot == slot), None)
            if entry is None:
                continue
            paddr = (
                expected.forwardEntries_0_paddr
                if slot == 0
                else expected.forwardEntries_1_paddr
            )
            observed = (
                snapshot.forwardEntries_0_paddr
                if slot == 0
                else snapshot.forwardEntries_1_paddr
            )
            coverage.sample_page(paddr, entry.input_paddr & 0xFFF, observed & 0xFFF, slot)

        # C-FORWARD.
        forward_state = (
            expected.forwardValid_0 | (expected.forwardValid_1 << 1)
        )
        if forward_state == 1:
            fwd_state_code = 1
        elif forward_state == 2:
            fwd_state_code = 2
        elif forward_state == 3:
            fwd_state_code = 3
        else:
            fwd_state_code = 0
        clear_event = -1
        if events.reset is not None:
            clear_event = 2
        elif events.cancelled:
            clear_event = 1
        elif events.consumed:
            clear_event = 0
        elif any(
            accepted.prev_slot_fate in ("consumed", "cancelled")
            for accepted in events.accepted
        ):
            clear_event = 3
        if clear_event >= 0 and forward_state == 0:
            compare_state = 2
        elif forward_state:
            compare_state = 1
        else:
            compare_state = 0
        coverage.sample_forward(fwd_state_code, clear_event, compare_state)

        # C-HOLD.
        backpressure = snapshot.deq_ready == 0 and occ_before > 0
        if backpressure:
            self._hold_run += 1
            hold_class = 0 if self._hold_run == 1 else (1 if self._hold_run <= 4 else 2)
            coverage.sample_hold(0 if occ_before == 1 else 1, hold_class)
            if self._hold_run >= 2:
                coverage.sample_hold(3, hold_class)
        else:
            if self._hold_run > 0 and events.consumed:
                hold_class = 0 if self._hold_run == 1 else (1 if self._hold_run <= 4 else 2)
                coverage.sample_hold(4, hold_class)
                if events.occupancy_after > 0:
                    coverage.sample_hold(5, hold_class)
            self._hold_run = 0
        if disabled_changed and occ_before > 0:
            coverage.sample_hold(2, 1)

        # C-REDIRECT.
        if events.redirect is not None:
            redirect = events.redirect
            cutoff = redirect.cutoff
            cancel_count = len(events.cancelled)
            relations: list[int] = []
            if occ_before == 0:
                relations.append(0)
            if any(item.sq == cutoff for item in events.cancelled):
                relations.append(1)
            if events.occupancy_after > 0:
                relations.append(2)
            if any(
                item.sq != cutoff and item.sq.is_not_before(cutoff)
                for item in events.cancelled
            ):
                relations.append(3)
            if events.consumed and cancel_count:
                relations.append(4)
            if self._prev_redirect:
                relations.append(5)
            if (
                cutoff.value in (0, 63)
                or cutoff.first_flag != 0
                or cutoff.second_flag != 0
            ):
                relations.append(6)
            if not relations:
                raise AssertionError(
                    "redirect coverage classification produced no class"
                )
            for relation in relations:
                coverage.sample_redirect(relation, cancel_count, cutoff.value)

        # C-REUSE.
        for accepted in events.accepted:
            if accepted.prev_slot_fate not in ("consumed", "cancelled"):
                continue
            outcome = 0
            same_page = (
                accepted.prev_slot_page is not None
                and accepted.prev_slot_page == accepted.page
            )
            if accepted.prev_slot_fate == "consumed":
                coverage.sample_reuse(0, outcome)
            else:
                coverage.sample_reuse(1, outcome)
            coverage.sample_reuse(2 if same_page else 3, outcome)
            coverage.sample_reuse(4 + accepted.slot, outcome)
            self._reused_uids.add(accepted.uid)
        for consumed in events.consumed:
            if consumed.uid in self._reused_uids:
                coverage.sample_reuse(0, 1)
                coverage.sample_reuse(4 + consumed.slot, 1)
                self._reused_uids.discard(consumed.uid)

        # C-RESET post-reset new UID obligation coverage.
        for accepted in events.accepted:
            if self._reset_aborted_seen:
                self._post_reset_uids.add(accepted.uid)
        for consumed in events.consumed:
            if consumed.uid in self._post_reset_uids:
                coverage.sample_reset(self._last_reset_state, 2)
                self._post_reset_uids.discard(consumed.uid)

        # C-IDLE.
        if not any_lane:
            if occ_before == 0:
                ready_match = snapshot.lane0.sq == snapshot.addr_ready_ptr
                coverage.sample_idle(0 if ready_match else 1, 0)
                coverage.sample_idle(5, 0)
            if disabled_changed and occ_before > 0:
                coverage.sample_idle(2, min(occ_before, 2))
            if expected.toDeqModule_valid == 0:
                coverage.sample_idle(3, min(occ_before, 2))
            if expected.forwardValid_0 == 0 and expected.forwardValid_1 == 0:
                coverage.sample_idle(4, min(occ_before, 2))

        # C-CONCURRENT: each applicable class of the same compared cycle is
        # sampled separately so drain/wrap classes are not shadowed by accept.
        concurrent_events: list[int] = []
        if events.accepted:
            concurrent_events.append(0)
        if events.consumed:
            concurrent_events.append(1)
        if events.cancelled:
            concurrent_events.append(2)
        if backpressure:
            concurrent_events.append(3)
        if events.accepted and self.model.next_seq > 2:
            concurrent_events.append(4)
        if disabled_changed:
            concurrent_events.append(5)
        if (
            events.consumed
            and events.occupancy_before > 0
            and events.occupancy_after == 0
        ):
            concurrent_events.append(6)
        balanced = (
            not self.model.queue
            and not self.model.pending_witness_uids()
            and self.model.accepted_count
            == self.model.consumed_count + self.model.cancelled_count
        )
        outstanding = min(self.model.occupancy, 2)
        for concurrent_event in concurrent_events:
            coverage.sample_concurrent(concurrent_event, outstanding, balanced)

        self._prev_consumed = bool(events.consumed)
        self._prev_redirect = events.redirect is not None
