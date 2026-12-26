"""Independent output checker and obligation tracker for VirtualLoadQueue.

The checker never reads DUT internals or driver logs.  It compares immutable
output observations with expected values supplied by the independent model and
tracks per-identity obligations (offered -> accepted -> completed/cancelled).
Invalid-output payloads (valid=0) are explicitly treated as don't-care rather
than compared.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set

from toffee import Scoreboard

__all__ = [
    "CheckerError",
    "ObligationError",
    "OutputComparisonError",
    "OUTPUT_FIELDS",
    "normalize_output_for_compare",
    "extract_output_fields",
    "ObligationTracker",
    "VirtualLoadQueueChecker",
]


class CheckerError(AssertionError):
    """Base error for environment checker failures."""


class OutputComparisonError(CheckerError):
    """Output payload/valid/timing mismatch against independent expected."""


class ObligationError(CheckerError):
    """Per-identity completion obligation violation."""


OUTPUT_FIELDS = (
    "ld_wb_ptr_flag",
    "ld_wb_ptr_value",
    "lq_deq_valid",
    "lq_deq_bits",
    "lq_redirect_valid",
    "lq_redirect_flag",
    "lq_redirect_value",
    "lq_recover_stall",
)

_RAW_OUTPUT_KEYS = {
    "ld_wb_ptr_flag": "ld_wb_ptr_flag",
    "ld_wb_ptr_value": "ld_wb_ptr_value",
    "lq_deq_valid": "deq_valid",
    "lq_deq_bits": "deq_bits",
    "lq_redirect_valid": "redirect_out_valid",
    "lq_redirect_flag": "redirect_out_flag",
    "lq_redirect_value": "redirect_out_value",
    "lq_recover_stall": "recover_stall",
}

_IGNORED = "<don't-care>"


def extract_output_fields(source: Any) -> Dict[str, int]:
    """Extract the 8 output fields from a snapshot or dict-like value."""
    if hasattr(source, "out") and not isinstance(source, Mapping):
        values = tuple(int(value) for value in source.out)
        if len(values) != len(OUTPUT_FIELDS):
            raise CheckerError("snapshot out tuple has wrong length")
        return dict(zip(OUTPUT_FIELDS, values))
    if isinstance(source, Mapping):
        result: Dict[str, int] = {}
        for canonical, raw_key in _RAW_OUTPUT_KEYS.items():
            if canonical in source:
                result[canonical] = int(source[canonical])
            elif raw_key in source:
                result[canonical] = int(source[raw_key])
            else:
                raise KeyError(
                    "output source missing %r (or %r)" % (canonical, raw_key)
                )
        return result
    raise TypeError("unsupported output source %r" % (type(source).__name__,))


def normalize_output_for_compare(source: Any) -> Dict[str, Any]:
    """Normalize outputs with valid-gated payload comparison semantics.

    * lq_deq_bits is compared only when lq_deq_valid=1 on both sides.
    * lq_redirect_bits_flag/value are compared only when
      lq_redirect_valid=1 on both sides.
    * A valid mismatch itself is always compared and therefore detected.
    """
    outputs = extract_output_fields(source)
    normalized: Dict[str, Any] = {
        "ld_wb_ptr_flag": outputs["ld_wb_ptr_flag"],
        "ld_wb_ptr_value": outputs["ld_wb_ptr_value"],
        "lq_deq_valid": outputs["lq_deq_valid"],
        "lq_deq_bits": outputs["lq_deq_bits"]
        if outputs["lq_deq_valid"]
        else _IGNORED,
        "lq_redirect_valid": outputs["lq_redirect_valid"],
        "lq_redirect_flag": outputs["lq_redirect_flag"]
        if outputs["lq_redirect_valid"]
        else _IGNORED,
        "lq_redirect_value": outputs["lq_redirect_value"]
        if outputs["lq_redirect_valid"]
        else _IGNORED,
        "lq_recover_stall": outputs["lq_recover_stall"],
    }
    return normalized


class ObligationTracker:
    """Per-identity offered/accepted/completed/cancelled/outstanding ledger."""

    def __init__(self) -> None:
        self._states: Dict[Any, str] = {}
        self._meta: Dict[Any, Any] = {}

    def _require(self, uid: Any) -> str:
        if uid not in self._states:
            raise ObligationError("unknown obligation identity %r" % (uid,))
        return self._states[uid]

    def offer(self, uid: Any, meta: Any = None) -> None:
        state = self._states.get(uid)
        if state is not None:
            raise ObligationError(
                "duplicate offer for identity %r in state %s" % (uid, state)
            )
        self._states[uid] = "offered"
        self._meta[uid] = meta

    def accept(self, uid: Any) -> None:
        state = self._require(uid)
        if state != "offered":
            raise ObligationError(
                "cannot accept identity %r from state %s" % (uid, state)
            )
        self._states[uid] = "accepted"

    def complete(self, uid: Any) -> None:
        state = self._require(uid)
        if state == "completed":
            raise ObligationError("duplicate completion for identity %r" % (uid,))
        if state != "accepted":
            raise ObligationError(
                "cannot complete identity %r from state %s" % (uid, state)
            )
        self._states[uid] = "completed"

    def cancel(self, uid: Any) -> None:
        state = self._require(uid)
        if state in ("completed", "cancelled"):
            raise ObligationError(
                "cannot cancel identity %r from state %s" % (uid, state)
            )
        self._states[uid] = "cancelled"

    def outstanding(self) -> Set[Any]:
        return {uid for uid, state in self._states.items() if state == "accepted"}

    def unaccepted(self) -> Set[Any]:
        return {uid for uid, state in self._states.items() if state == "offered"}

    def counts(self) -> Dict[str, int]:
        states = list(self._states.values())
        return {
            "offered": states.count("offered"),
            "accepted": states.count("accepted"),
            "completed": states.count("completed"),
            "cancelled": states.count("cancelled"),
            "outstanding": states.count("accepted"),
            "total": len(states),
        }

    def finish(self, timeout_cycles: int = 0) -> Dict[str, int]:
        """Fail on zero-accept or accepted-but-not-completed obligations."""
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        unaccepted = sorted(self.unaccepted(), key=repr)
        if unaccepted:
            raise ObligationError(
                "zero accept: offered but never accepted identities: %r"
                % (unaccepted,)
            )
        outstanding = sorted(self.outstanding(), key=repr)
        if outstanding:
            raise ObligationError(
                "accepted but not completed identities: %r" % (outstanding,)
            )
        return self.counts()


class VirtualLoadQueueChecker:
    """Direct output comparison through Toffee Scoreboard + obligations."""

    def __init__(self) -> None:
        self.scoreboard = Scoreboard("vlq_output_checker")
        self.obligations = ObligationTracker()
        self.checked = 0
        self.last_expected = None
        self.last_actual = None
        self.coverage_observer = None

    def observe(self, snapshot: Any) -> Dict[str, Any]:
        """Validate the observed snapshot shape; return coverage classifications."""
        extract_output_fields(snapshot)
        if self.coverage_observer is None:
            from env.coverage_observer import CoverageObserver

            self.coverage_observer = CoverageObserver()
        return self.coverage_observer.observe(snapshot)

    def check_outputs(self, expected: Any, actual: Any) -> None:
        """Compare one rising-edge output observation with independent expected."""
        normalized_expected = normalize_output_for_compare(expected)
        normalized_actual = normalize_output_for_compare(actual)
        self.scoreboard.check(
            expected=normalized_expected, actual=normalized_actual
        )
        self.checked += 1
        self.last_expected = normalized_expected
        self.last_actual = normalized_actual

    def finish(self, timeout_cycles: int = 0) -> Dict[str, int]:
        """Check remaining obligations without fabricating responses or resets."""
        return self.obligations.finish(timeout_cycles=timeout_cycles)

    @property
    def status(self) -> Dict[str, Any]:
        return {
            "checked": self.checked,
            "scoreboard": self.scoreboard.status,
            "obligations": self.obligations.counts(),
        }
