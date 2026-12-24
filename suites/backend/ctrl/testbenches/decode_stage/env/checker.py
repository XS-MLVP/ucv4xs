"""Independent protocol checker for the DecodeStage transaction environment.

Expected values are derived only from the accepted confirmed protocol clauses and
from peer-driven inputs in the same snapshot.  They never read a DUT output to
build the expected value for that same output.  Functional decode, trap trigger
sets and completion accounting require the reference model introduced in a later
stage and are deliberately not claimed here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from .monitor import DecodeSnapshot, _as_int


class CheckerMismatch(AssertionError):
    """A confirmed protocol invariant was violated by the sampled DUT response."""


@dataclass(frozen=True)
class CheckerReport:
    samples: int
    ready_checks: int
    rat_hold_checks: int
    stall_checks: int
    accepted_mops: int
    fired_uops: int
    ok: bool
    notes: Tuple[str, ...]


class DecodeChecker:
    """Check confirmed protocol invariants on every rising-edge snapshot."""

    def __init__(self) -> None:
        self.samples = 0
        self.ready_checks = 0
        self.rat_hold_checks = 0
        self.stall_checks = 0
        self.accepted_mops = 0
        self.fired_uops = 0

    def record_accept(self, offer, event) -> None:
        self.accepted_mops += 1

    def observe(self, snapshot: DecodeSnapshot) -> None:
        self.samples += 1
        self._check_ready(snapshot)
        self._check_rat_hold(snapshot)
        self._check_stall(snapshot)
        self.fired_uops += sum(
            1
            for index in range(8)
            if snapshot.uop_valid[index] and snapshot.uop_ready[index]
        )

    def _check_ready(self, snapshot: DecodeSnapshot) -> None:
        expected_mop0 = 0 if snapshot.redirect_valid else snapshot.uop_ready[0]
        actual_mop0 = snapshot.mop_ready[0]
        self.ready_checks += 1
        if expected_mop0 != actual_mop0:
            raise CheckerMismatch(
                f"tick={snapshot.tick}: in_mop_0_ready expected={expected_mop0} "
                f"(out_uop_0_ready & ~in_redirect_valid) actual={actual_mop0}"
            )
        for index in range(1, 8):
            self.ready_checks += 1
            if snapshot.mop_ready[index] and not snapshot.uop_ready[0]:
                raise CheckerMismatch(
                    f"tick={snapshot.tick}: in_mop_{index}_ready=1 while "
                    f"out_uop_0_ready=0; acceptVec_i & out_uop_0_ready expected 0"
                )

    def _check_rat_hold(self, snapshot: DecodeSnapshot) -> None:
        for index in range(8):
            expected = 0 if snapshot.uop_ready[index] else 1
            payload = snapshot.uop_payload[index]
            for field in payload:
                if field.endswith("_hold"):
                    self.rat_hold_checks += 1
                    actual = _as_int(payload[field])
                    if actual != expected:
                        raise CheckerMismatch(
                            f"tick={snapshot.tick}: uop{index}.{field} expected="
                            f"{expected} (~out_uop_{index}_ready) actual={actual}"
                        )

    def _check_stall(self, snapshot: DecodeSnapshot) -> None:
        for index in range(min(len(snapshot.stall_in), len(snapshot.stall_out))):
            self.stall_checks += 1
            if snapshot.stall_out[index] != snapshot.stall_in[index]:
                raise CheckerMismatch(
                    f"tick={snapshot.tick}: stallReason_out_reason_{index} expected="
                    f"{snapshot.stall_in[index]} actual={snapshot.stall_out[index]}"
                )

    def finish(self) -> CheckerReport:
        return CheckerReport(
            samples=self.samples,
            ready_checks=self.ready_checks,
            rat_hold_checks=self.rat_hold_checks,
            stall_checks=self.stall_checks,
            accepted_mops=self.accepted_mops,
            fired_uops=self.fired_uops,
            ok=True,
            notes=(
                "protocol invariants only: ready equality, RAT hold=~ready, stall pass-through",
                "decode payload, trap trigger set and per-identity completion are deferred "
                "to the reference-model stage",
            ),
        )
