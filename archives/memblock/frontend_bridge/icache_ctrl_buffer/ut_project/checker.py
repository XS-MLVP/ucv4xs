"""Cycle-accurate checker and identity/field comparison for ICacheCtrlBuffer.

One immutable DriveStable snapshot per clock cycle feeds the independent
software FIFO model (model.py) and the functional coverage classifier in the
same consumption path.  Expected payloads come only from transactions captured
at input handshakes; DUT internal signals and output values are never used to
construct expected answers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from model import ICacheCtrlBufferModel
from transactions import (
    ARequest,
    DResponse,
    compare_visible_fields,
    sample_d_zero_bound_fields,
    sample_visible_fields,
)


class CheckerError(AssertionError):
    """First functional control, timing, field or completion mismatch."""


@dataclass(slots=True)
class CheckerStats:
    checked_cycles: int = 0
    reset_cycles: int = 0
    accepted_a: int = 0
    delivered_a: int = 0
    accepted_d: int = 0
    delivered_d: int = 0
    d_zero_bound_observed: int = 0
    d_zero_bound_nonzero: int = 0
    delivered_identities: list[tuple[str, int]] = field(default_factory=list)


class ICacheCtrlBufferChecker:
    """Compare both independent channels against one shared per-cycle snapshot."""

    def __init__(self, coverage: Any = None) -> None:
        self.model = ICacheCtrlBufferModel()
        self.coverage = coverage
        self.stats = CheckerStats()
        self._in_reset = False
        self.last_snapshot: Mapping[str, int] | None = None

    @property
    def accepted_a(self) -> int:
        return self.model.a.accepted_total

    @property
    def delivered_a(self) -> int:
        return self.model.a.delivered_total

    @property
    def accepted_d(self) -> int:
        return self.model.d.accepted_total

    @property
    def delivered_d(self) -> int:
        return self.model.d.delivered_total

    @property
    def outstanding_a(self) -> int:
        return self.model.a.outstanding

    @property
    def outstanding_d(self) -> int:
        return self.model.d.outstanding

    def _control_errors(self, snapshot: Mapping[str, int]) -> list[str]:
        errors: list[str] = []
        a_in_ready = bool(int(snapshot["a_in_ready"]))
        a_out_valid = bool(int(snapshot["a_out_valid"]))
        d_in_ready = bool(int(snapshot["d_out_ready"]))
        d_out_valid = bool(int(snapshot["d_in_valid"]))

        if a_in_ready != self.model.a.in_ready:
            errors.append(
                "A input ready mismatch: "
                f"expected={int(self.model.a.in_ready)} actual={int(a_in_ready)} "
                f"(stage1={self.model.a.stage1_count}, stage2={self.model.a.stage2_count})"
            )
        if a_out_valid != self.model.a.out_valid:
            errors.append(
                "A output valid mismatch: "
                f"expected={int(self.model.a.out_valid)} actual={int(a_out_valid)} "
                f"(stage1={self.model.a.stage1_count}, stage2={self.model.a.stage2_count})"
            )
        if d_in_ready != self.model.d.in_ready:
            errors.append(
                "D input ready (auto_out_d_ready) mismatch: "
                f"expected={int(self.model.d.in_ready)} actual={int(d_in_ready)} "
                f"(stage1={self.model.d.stage1_count}, stage2={self.model.d.stage2_count})"
            )
        if d_out_valid != self.model.d.out_valid:
            errors.append(
                "D output valid (auto_in_d_valid) mismatch: "
                f"expected={int(self.model.d.out_valid)} actual={int(d_out_valid)} "
                f"(stage1={self.model.d.stage1_count}, stage2={self.model.d.stage2_count})"
            )
        if self.model.a.out_valid and a_out_valid:
            head = self.model.a.head
            assert head is not None
            expected = head.item.visible_values()
            actual = sample_visible_fields("A", snapshot)
            errors.extend(
                compare_visible_fields("A", head.sequence, expected, actual)
            )
        if self.model.d.out_valid and d_out_valid:
            head = self.model.d.head
            assert head is not None
            expected = head.item.visible_values()
            actual = sample_visible_fields("D", snapshot)
            errors.extend(
                compare_visible_fields("D", head.sequence, expected, actual)
            )
        return errors

    def check_cycle(self, snapshot: Mapping[str, int]) -> tuple[bool, bool, bool, bool]:
        """Check one pre-rising-edge snapshot and advance the independent model."""

        self.stats.checked_cycles += 1
        self.last_snapshot = dict(snapshot)
        if int(snapshot.get("reset", 0)):
            self.stats.reset_cycles += 1
            if not self._in_reset:
                self.model.reset()
                self._in_reset = True
            if self.coverage is not None:
                self.coverage.sample_cycle(snapshot)
            return False, False, False, False

        self._in_reset = False
        a_input_valid = bool(int(snapshot["a_in_valid"]))
        d_input_valid = bool(int(snapshot["d_out_valid"]))
        a_input = ARequest.from_snapshot(snapshot) if a_input_valid else None
        d_input = DResponse.from_snapshot(snapshot) if d_input_valid else None

        errors = self._control_errors(snapshot)
        if errors:
            cycle = snapshot.get("cycle", self.stats.checked_cycles)
            tick = snapshot.get("tick", "?")
            raise CheckerError(f"cycle={cycle} tick={tick}: " + "; ".join(errors))

        # Observe D zero-bound fields structurally; this is open O-2 observation,
        # not a functional PASS claim for denied/corrupt semantics.
        if bool(int(snapshot["d_in_valid"])):
            zero_fields = sample_d_zero_bound_fields(snapshot)
            if all(value == 0 for value in zero_fields.values()):
                self.stats.d_zero_bound_observed += 1
            else:
                self.stats.d_zero_bound_nonzero += 1

        a_accepted, a_delivered, _ = self.model.a.step(
            input_item=a_input,
            input_valid=a_input_valid,
            output_ready=bool(int(snapshot["a_out_ready"])),
            tick=snapshot.get("tick"),
        )
        d_accepted, d_delivered, _ = self.model.d.step(
            input_item=d_input,
            input_valid=d_input_valid,
            output_ready=bool(int(snapshot["d_in_ready"])),
            tick=snapshot.get("tick"),
        )
        if a_delivered:
            self.stats.delivered_identities.append(("A", self.model.a.delivered_total))
        if d_delivered:
            self.stats.delivered_identities.append(("D", self.model.d.delivered_total))
        self.stats.accepted_a = self.model.a.accepted_total
        self.stats.delivered_a = self.model.a.delivered_total
        self.stats.accepted_d = self.model.d.accepted_total
        self.stats.delivered_d = self.model.d.delivered_total

        if self.coverage is not None:
            self.coverage.sample_cycle(snapshot)
        return a_accepted, a_delivered, d_accepted, d_delivered

    def assert_complete(self, label: str = "finish") -> None:
        """Require every accepted entry to be delivered exactly once."""

        errors = self.model.finish_errors()
        if errors:
            raise CheckerError(f"{label}: completion obligation failed: " + "; ".join(errors))

    def state(self) -> dict[str, Any]:
        return {
            "a": self.model.a.snapshot_state(),
            "d": self.model.d.snapshot_state(),
            "stats": {
                "checked_cycles": self.stats.checked_cycles,
                "reset_cycles": self.stats.reset_cycles,
                "accepted_a": self.stats.accepted_a,
                "delivered_a": self.stats.delivered_a,
                "accepted_d": self.stats.accepted_d,
                "delivered_d": self.stats.delivered_d,
                "d_zero_bound_observed": self.stats.d_zero_bound_observed,
                "d_zero_bound_nonzero": self.stats.d_zero_bound_nonzero,
            },
        }


__all__ = ["CheckerError", "CheckerStats", "ICacheCtrlBufferChecker"]
