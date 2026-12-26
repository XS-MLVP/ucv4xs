"""Independent checker and shadow pipeline for LoadUnitDataPath.

The checker consumes immutable CycleSnapshot objects produced by the monitor on
each public rising edge.  It reconstructs the fixed 2-cycle valid/tail history
only from public inputs (io_s1Meta_valid, io_reset, metadata bits and S2
responses), computes expected outputs with model.py, and compares both 128-bit
S3 outputs through a Toffee Scoreboard.  It never reads DUT internal registers.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable

from toffee import Scoreboard

from model import extend_data, merge_data, shift_right, tail_merge
from transactions import (
    CycleSnapshot,
    ExpectedOutput,
    S1Meta,
    S2Response,
    S3Output,
)


@dataclass(frozen=True, slots=True)
class ComparisonRecord:
    """Bounded trace entry for one compared S3 valid beat."""

    tick: int
    accepted_tick: int | None
    meta: S1Meta
    response: S2Response
    expected: ExpectedOutput
    actual: S3Output
    is_tail: bool
    head_offset: int
    head_shifted: int
    passed: bool


class LoadUnitDataPathChecker:
    """Shadow-pipeline checker with explicit accepted/compared/cancelled ledger."""

    def __init__(
        self,
        *,
        scoreboard: Scoreboard | None = None,
        on_compared: Callable[[ComparisonRecord], None] | None = None,
        on_reset: Callable[[CycleSnapshot, bool], None] | None = None,
        on_bubble: Callable[[CycleSnapshot], None] | None = None,
        history_size: int = 256,
    ) -> None:
        self.scoreboard = scoreboard or Scoreboard("LoadUnitDataPath.s3_output")
        self.on_compared = on_compared
        self.on_reset = on_reset
        self.on_bubble = on_bubble
        self.history: deque[ComparisonRecord] = deque(maxlen=history_size)

        # Shadow state after the previous processed rising edge (pre-edge values
        # for the next snapshot).
        self.s2_valid = False
        self.s2_meta: S1Meta | None = None
        self.s2_accepted_tick: int | None = None
        self.is_unalign_tail = False
        self.unalign_head_offset = 0
        self.s3_valid = False
        self.s3_meta: S1Meta | None = None
        self.s3_data = 0
        self.s3_is_tail = False
        self.s3_tail_head_offset = 0
        self.s3_bank_offset = 0
        self.s3_accepted_tick: int | None = None
        self.s3_expected: ExpectedOutput | None = None
        self.s3_response: S2Response | None = None
        self.s4_shift_head = 0

        # Ledger and observation counters.
        self.accepted = 0
        self.compared = 0
        self.passed = 0
        self.failed = 0
        self.cancelled = 0
        self.reset_events = 0
        self.inflight_reset_events = 0
        self.last_tick: int | None = None
        self.last_reset_context: str | None = None
        self.first_failure: BaseException | None = None

    @property
    def outstanding(self) -> int:
        return self.accepted - self.compared - self.cancelled

    @property
    def ok(self) -> bool:
        return self.first_failure is None and self.outstanding == 0

    def _record(
        self,
        *,
        tick: int,
        accepted_tick: int | None,
        meta: S1Meta,
        response: S2Response,
        expected: ExpectedOutput,
        actual: S3Output,
        is_tail: bool,
        head_offset: int,
        head_shifted: int,
        passed: bool,
    ) -> ComparisonRecord:
        record = ComparisonRecord(
            tick=tick,
            accepted_tick=accepted_tick,
            meta=meta,
            response=response,
            expected=expected,
            actual=actual,
            is_tail=is_tail,
            head_offset=head_offset,
            head_shifted=head_shifted,
            passed=passed,
        )
        self.history.append(record)
        if self.on_compared is not None:
            self.on_compared(record)
        return record

    def on_snapshot(self, snapshot: CycleSnapshot) -> None:
        """Consume one same-edge snapshot and compare any valid S3 beat."""
        if self.last_tick is not None and snapshot.tick <= self.last_tick:
            raise AssertionError(
                f"snapshot tick {snapshot.tick} is not increasing after {self.last_tick}"
            )
        self.last_tick = snapshot.tick

        # 1. Snapshot outputs correspond to shadow state produced by the
        #    previous edge.  Compare only on valid beats and never while reset
        #    is asserted (async reset clears valid before this sample).
        if snapshot.reset:
            inflight = (1 if self.s2_valid else 0) + (1 if self.s3_valid else 0)
            self.cancelled += inflight
            self.reset_events += 1
            if inflight:
                self.inflight_reset_events += 1
                self.last_reset_context = "inflight"
            else:
                self.last_reset_context = "empty_idle"
            self.s2_valid = False
            self.s2_meta = None
            self.s2_accepted_tick = None
            self.is_unalign_tail = False
            self.s3_valid = False
            self.s3_meta = None
            self.s3_accepted_tick = None
            self.s3_expected = None
            self.s3_response = None
            if self.on_reset is not None:
                self.on_reset(snapshot, bool(inflight))
            return

        if self.s3_valid:
            if self.s3_meta is None or self.s3_expected is None or self.s3_response is None:
                raise AssertionError("shadow S3 valid beat has no expected output")
            self.compared += 1
            try:
                self.scoreboard.check(
                    expected={
                        "shift_data": self.s3_expected.shift_data,
                        "shift_and_ext_data": self.s3_expected.shift_and_ext_data,
                    },
                    actual={
                        "shift_data": snapshot.s3_output.shift_data,
                        "shift_and_ext_data": snapshot.s3_output.shift_and_ext_data,
                    },
                )
            except BaseException as error:
                self.failed += 1
                if self.first_failure is None:
                    self.first_failure = error
                self._record(
                    tick=snapshot.tick,
                    accepted_tick=self.s3_accepted_tick,
                    meta=self.s3_meta,
                    response=self.s3_response,
                    expected=self.s3_expected,
                    actual=snapshot.s3_output,
                    is_tail=self.s3_is_tail,
                    head_offset=self.s3_tail_head_offset,
                    head_shifted=self.s4_shift_head,
                    passed=False,
                )
                raise
            else:
                self.passed += 1
                self._record(
                    tick=snapshot.tick,
                    accepted_tick=self.s3_accepted_tick,
                    meta=self.s3_meta,
                    response=self.s3_response,
                    expected=self.s3_expected,
                    actual=snapshot.s3_output,
                    is_tail=self.s3_is_tail,
                    head_offset=self.s3_tail_head_offset,
                    head_shifted=self.s4_shift_head,
                    passed=True,
                )

        # 2. Process the current rising edge from pre-edge shadow state.
        old_s2_valid = self.s2_valid
        old_s2_meta = self.s2_meta
        old_s2_tick = self.s2_accepted_tick

        new_s4_shift_head = (
            shift_right(self.s3_data, self.s3_bank_offset)
            if self.s3_valid
            else self.s4_shift_head
        )

        new_s3_valid = old_s2_valid
        if new_s3_valid:
            if old_s2_meta is None:
                raise AssertionError("shadow S2 valid beat has no metadata")
            new_s3_data = merge_data(old_s2_meta, snapshot.s2_response)
            new_s3_is_tail = self.is_unalign_tail
            new_s3_tail_head_offset = self.unalign_head_offset
            new_s3_bank_offset = old_s2_meta.bank_offset
            new_s3_meta = old_s2_meta
            new_s3_accepted_tick = old_s2_tick
            new_s3_response = snapshot.s2_response
            head_shifted = shift_right(new_s3_data, new_s3_bank_offset)
            if new_s3_is_tail:
                expected_shift = tail_merge(
                    new_s4_shift_head, new_s3_data, new_s3_tail_head_offset
                )
            else:
                expected_shift = head_shifted
            expected_ext = extend_data(
                expected_shift, new_s3_meta.fu_op_type, new_s3_meta.fp_wen
            )
            new_s3_expected: ExpectedOutput | None = ExpectedOutput(
                shift_data=expected_shift,
                shift_and_ext_data=expected_ext,
            )
        else:
            new_s3_data = self.s3_data
            new_s3_is_tail = self.s3_is_tail
            new_s3_tail_head_offset = self.s3_tail_head_offset
            new_s3_bank_offset = self.s3_bank_offset
            new_s3_meta = self.s3_meta
            new_s3_accepted_tick = self.s3_accepted_tick
            new_s3_response = self.s3_response
            new_s3_expected = None

        new_is_unalign_tail = bool(
            old_s2_valid and old_s2_meta is not None and old_s2_meta.is_unalign_head
        )
        new_unalign_head_offset = (
            old_s2_meta.bank_offset
            if new_is_unalign_tail and old_s2_meta is not None
            else self.unalign_head_offset
        )

        incoming = snapshot.s1_meta
        new_s2_valid = incoming.valid
        new_s2_meta = incoming if incoming.valid else None
        new_s2_tick = snapshot.tick if incoming.valid else None
        if incoming.valid:
            self.accepted += 1

        # A bubble beat carries no S3 payload comparison and no new S1
        # acceptance; the coverage path records it separately from valid beats.
        if self.on_bubble is not None and not self.s3_valid and not incoming.valid:
            self.on_bubble(snapshot)

        # Commit state for the next edge.
        self.s2_valid = new_s2_valid
        self.s2_meta = new_s2_meta
        self.s2_accepted_tick = new_s2_tick
        self.is_unalign_tail = new_is_unalign_tail
        self.unalign_head_offset = new_unalign_head_offset
        self.s3_valid = new_s3_valid
        self.s3_meta = new_s3_meta
        self.s3_data = new_s3_data
        self.s3_is_tail = new_s3_is_tail
        self.s3_tail_head_offset = new_s3_tail_head_offset
        self.s3_bank_offset = new_s3_bank_offset
        self.s3_accepted_tick = new_s3_accepted_tick
        self.s3_expected = new_s3_expected
        self.s3_response = new_s3_response
        self.s4_shift_head = new_s4_shift_head
