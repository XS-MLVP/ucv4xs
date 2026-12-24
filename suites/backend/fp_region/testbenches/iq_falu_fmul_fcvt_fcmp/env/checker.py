"""Independent checker / oracle for the IssueQueue environment.

``expected`` is derived only from the producer-side input history and the
accepted design requirements (2+18 occupancy, reset clears, deq identity comes
from the offered payload). It never reads a DUT output to synthesise expected.

Coverage scope handled here (infrastructure stage): reset quiet, occupancy
bounds, occupancy equality under a stated precondition (no emission, response,
flush or cancel observed), and deq payload identity against the input history.
Full two-level age arbitration and response-window modelling belong to later
model/scenario stages and are not claimed by this checker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .transactions import EnqTransaction, CycleSnapshot, deq_identity


class CheckFailure(AssertionError):
    """A comparison failed at the promised checker point."""


MAX_ENTRIES = 20
FAST_ENTRIES = 18
STAGING_ENTRIES = 2


@dataclass
class QueueChecker:
    """Input-history oracle with explicit occupancy obligations."""

    offers: list[EnqTransaction] = field(default_factory=list)
    accepted: list[EnqTransaction] = field(default_factory=list)
    issued: list[EnqTransaction] = field(default_factory=list)
    released: int = 0
    cancelled: int = 0
    flushed: int = 0
    _prev_valid_num: int = 0
    _last_deq_valid: bool = False
    _deq_however: int = 0

    # ----- offer bookkeeping -------------------------------------------------
    def record_offer(self, txn: EnqTransaction) -> None:
        """Remember a request the producer offered (whether or not accepted)."""
        self.offers.append(txn)

    def record_accept(self, txn: EnqTransaction) -> None:
        """Remember an offer observed accepted at the sampling edge."""
        self.accepted.append(txn)

    def record_release(self, count: int = 1) -> None:
        self.released += count

    def record_cancel(self, count: int = 1) -> None:
        self.cancelled += count

    def record_flush(self, count: int = 1) -> None:
        self.flushed += count

    def outstanding(self) -> list[EnqTransaction]:
        removed = self.released + self.cancelled + self.flushed
        return list(self.accepted[: max(0, len(self.accepted) - removed)])

    def expected_occupancy(self) -> int:
        return max(0, len(self.accepted) - self.released - self.cancelled - self.flushed)

    # ----- direct comparisons ------------------------------------------------
    def check_reset_quiet(self, snapshot: CycleSnapshot) -> None:
        """R-RESET: after reset release validNum is 0 and deq is quiet."""
        if snapshot.valid_num() != 0:
            raise CheckFailure(
                f"reset: expected out_validNum=0, observed {snapshot.valid_num()} "
                f"at tick {snapshot.tick}"
            )
        if snapshot.deq_valid():
            raise CheckFailure(
                f"reset: expected out_deq_0_valid=0, observed 1 at tick {snapshot.tick}"
            )

    def check_status_range(self, snapshot: CycleSnapshot) -> None:
        value = snapshot.valid_num()
        if not 0 <= value <= MAX_ENTRIES:
            raise CheckFailure(
                f"status: out_validNum={value} outside [0,{MAX_ENTRIES}] "
                f"at tick {snapshot.tick}"
            )

    def check_occupancy(
        self, snapshot: CycleSnapshot, *, expected: int, context: str = ""
    ) -> None:
        actual = snapshot.valid_num()
        if actual != expected:
            raise CheckFailure(
                f"occupancy{(' (' + context + ')') if context else ''}: "
                f"expected out_validNum={expected}, observed {actual} "
                f"at tick {snapshot.tick}"
            )

    def check_can_accept_matches_free_slots(
        self, snapshot: CycleSnapshot, *, fast_occupied: int
    ) -> None:
        free = FAST_ENTRIES - fast_occupied
        expected = 1 if free >= 2 else 0
        actual = 1 if snapshot.can_accept() else 0
        if actual != expected:
            raise CheckFailure(
                f"canAccept: expected {expected} for free fast slots {free}, "
                f"observed {actual} at tick {snapshot.tick}"
            )

    def check_deq_payload(self, snapshot: CycleSnapshot) -> EnqTransaction | None:
        """Match one deq emission to an unissued offered payload.

        Returns the matched offer, or ``None`` when deq.valid is low. Raises
        :class:`CheckFailure` when a valid emission does not match any
        outstanding input identity.
        """
        if not snapshot.deq_valid():
            self._last_deq_valid = False
            return None
        emitted = deq_identity(snapshot.deq)
        candidates = [offer for offer in self.accepted if offer not in self.issued]
        for offer in candidates:
            if offer.identity() == emitted:
                self.issued.append(offer)
                self._last_deq_valid = True
                return offer
        raise CheckFailure(
            "deq payload: valid emission at tick "
            f"{snapshot.tick} does not match any outstanding offered identity; "
            f"observed={emitted}"
        )

    def check_no_ghost_emission(self, snapshot: CycleSnapshot) -> None:
        if snapshot.deq_valid() and not self.outstanding():
            raise CheckFailure(
                f"deq valid at tick {snapshot.tick} but input history has no "
                "outstanding offered item"
            )

    def check_wbbusy_formula(self, snapshot: CycleSnapshot) -> None:
        """R-WBBUSY independent formula check on every sampled cycle.

        int valid = issued & gpWen & fuType[14]==0; fp valid = issued &
        fuType[14]==0; bits = latency + 3 for a valid reservation, otherwise 0.
        """
        int_valid = int(snapshot.wb_busy_int.get("valid", 0))
        fp_valid = int(snapshot.wb_busy_fp.get("valid", 0))
        int_bits = int(snapshot.wb_busy_int.get("bits", 0))
        fp_bits = int(snapshot.wb_busy_fp.get("bits", 0))
        if not snapshot.deq_valid():
            if int_valid or fp_valid or int_bits or fp_bits:
                raise CheckFailure(
                    "wbbusy: no emission but reservation present "
                    f"(int={int_valid}/{int_bits}, fp={fp_valid}/{fp_bits}) "
                    f"at tick {snapshot.tick}"
                )
            return
        fu_bit14 = (int(snapshot.deq.get("fuType", 0)) >> 14) & 1
        gp_wen = int(snapshot.deq.get("gpWen", 0))
        latency = int(snapshot.deq.get("latency", 0))
        expected_int = 1 if (gp_wen and fu_bit14 == 0) else 0
        expected_fp = 1 if fu_bit14 == 0 else 0
        expected_bits = (latency + 3) & 0xF if (expected_int or expected_fp) else 0
        if int_valid != expected_int or fp_valid != expected_fp:
            raise CheckFailure(
                "wbbusy: valid mismatch "
                f"int={int_valid} expected {expected_int}, "
                f"fp={fp_valid} expected {expected_fp} at tick {snapshot.tick}"
            )
        if int_valid and int_bits != expected_bits:
            raise CheckFailure(
                f"wbbusy: int bits={int_bits} expected {expected_bits} at tick {snapshot.tick}"
            )
        if fp_valid and fp_bits != expected_bits:
            raise CheckFailure(
                f"wbbusy: fp bits={fp_bits} expected {expected_bits} at tick {snapshot.tick}"
            )
        if not int_valid and int_bits != 0:
            raise CheckFailure(
                f"wbbusy: int invalid but bits={int_bits} at tick {snapshot.tick}"
            )
        if not fp_valid and fp_bits != 0:
            raise CheckFailure(
                f"wbbusy: fp invalid but bits={fp_bits} at tick {snapshot.tick}"
            )


__all__ = [
    "CheckFailure",
    "QueueChecker",
    "MAX_ENTRIES",
    "FAST_ENTRIES",
    "STAGING_ENTRIES",
]
