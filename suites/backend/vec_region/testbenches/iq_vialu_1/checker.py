"""Independent checker and obligations ledger for IssueQueueVialu_1.

The ledger keeps the four lifecycle stages distinct:

* offered  - the producer presented a request on an enqueue port.
* accepted - the DUT actually sampled the request into the queue; this is the
  point at which a completion obligation starts.
* issued   - the DUT emitted the entry on ``issue.req_0``.
* completed / cancelled - the obligation was settled by a writeback response
  or a flush.

``finish`` only requires *accepted* identities to be settled.  A request that
was offered but never accepted (for example because ``flush`` was asserted or
the queue was full) is not an outstanding obligation.

Expected payloads come from the producer history and the confirmed design
contract; DUT snapshots are only ever the actual side of a comparison.
"""

from __future__ import annotations

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import EnqUop, SignalSnapshot


class CheckerError(AssertionError):
    """Comparator or obligation failure with the offending field/identity."""


class IssueQueueChecker:
    """Track offered/accepted/issued work by identity and compare payloads."""

    def __init__(self):
        self.offered: dict[str, EnqUop] = {}
        self.accepted: dict[str, EnqUop] = {}
        self.issued: list[str] = []
        self.completed: set[str] = set()
        self.cancelled: set[str] = set()
        self.violations: list[str] = []

    def reset_ledger(self) -> None:
        self.offered.clear()
        self.accepted.clear()
        self.issued.clear()
        self.completed.clear()
        self.cancelled.clear()
        self.violations.clear()

    # -- lifecycle bookkeeping -------------------------------------------------
    def record_offer(self, uid: str, uop: EnqUop) -> None:
        if not uid:
            raise CheckerError("offered identity must be non-empty")
        if uid in self.offered or uid in self.accepted:
            raise CheckerError(f"duplicate offered identity {uid}")
        self.offered[uid] = uop

    def record_accept(self, uid: str, uop: EnqUop | None = None) -> None:
        """Start an obligation for an identity that the DUT accepted.

        ``uop`` is accepted for backward compatibility and, when supplied,
        records the offer in the same call.  Callers that already recorded the
        offer should pass only the identity.
        """
        if uop is not None:
            if uid not in self.offered:
                self.record_offer(uid, uop)
            elif self.offered[uid] != uop:
                raise CheckerError(
                    f"accepted payload for {uid} differs from offered payload"
                )
        if uid not in self.offered:
            raise CheckerError(f"accepted identity {uid} was never offered")
        if uid in self.accepted:
            raise CheckerError(f"duplicate accepted identity {uid}")
        self.accepted[uid] = self.offered[uid]

    def record_accept_unchecked(self, uid: str, uop: EnqUop) -> None:
        """Record an offer and accept together without a prior offer entry."""
        if uid in self.offered or uid in self.accepted:
            raise CheckerError(f"duplicate offered identity {uid}")
        self.offered[uid] = uop
        self.accepted[uid] = uop

    def require(self, uid: str) -> EnqUop:
        try:
            return self.accepted[uid]
        except KeyError as error:
            if uid in self.offered:
                raise CheckerError(f"identity {uid} was offered but not accepted") from error
            raise CheckerError(f"unknown identity {uid}") from error

    def lifecycle(self, uid: str) -> str:
        if uid in self.completed:
            return "completed"
        if uid in self.cancelled:
            return "cancelled"
        if uid in self.issued:
            return "issued"
        if uid in self.accepted:
            return "accepted"
        if uid in self.offered:
            return "offered"
        return "unknown"

    # -- comparisons -----------------------------------------------------------
    def expect_issue(
        self,
        uid: str,
        snapshot: SignalSnapshot,
        *,
        extra_expected: dict[str, int] | None = None,
        ignore: tuple[str, ...] = (),
    ) -> None:
        uop = self.require(uid)
        if uid in self.completed:
            raise CheckerError(f"identity {uid} already completed but issued again")
        if snapshot["valid"] != 1:
            raise CheckerError(f"expected {uid} to issue, but issue.valid=0")
        expected = uop.issue_expectation()
        if extra_expected:
            expected.update(extra_expected)
        mismatches = []
        for name, value in expected.items():
            if name in ignore:
                continue
            actual = snapshot[name]
            if actual != value:
                mismatches.append(f"{name}: expected={value} actual={actual}")
        if mismatches:
            raise CheckerError(
                f"identity {uid} issue payload mismatch: " + "; ".join(mismatches)
            )
        if uid not in self.issued:
            self.issued.append(uid)

    def expect_no_issue(self, snapshot: SignalSnapshot, reason: str = "") -> None:
        if snapshot["valid"] != 0:
            detail = f" ({reason})" if reason else ""
            raise CheckerError(
                f"expected issue.valid=0{detail}, observed valid=1 "
                f"robIdx={snapshot['bits_robIdx_value']} uopIdx={snapshot['bits_uopIdx']}"
            )

    def expect_status(self, snapshot: SignalSnapshot, occupancy: int, can_accept: int) -> None:
        actual_occupancy = snapshot["validNum"]
        actual_can_accept = snapshot["canAccept"]
        if actual_occupancy != occupancy:
            raise CheckerError(
                f"status.occupancy expected={occupancy} actual={actual_occupancy}"
            )
        if actual_can_accept != can_accept:
            raise CheckerError(
                f"status.canAccept expected={can_accept} actual={actual_can_accept}"
            )

    def expect_busy_out(
        self,
        snapshot: SignalSnapshot,
        *,
        vp_valid: int,
        vp_bits: int | None = None,
        v0_valid: int,
        v0_bits: int | None = None,
    ) -> None:
        pairs = [("vp._valid", vp_valid)]
        if vp_bits is not None:
            pairs.append(("vp._bits", vp_bits))
        pairs.append(("v0._valid", v0_valid))
        if v0_bits is not None:
            pairs.append(("v0._bits", v0_bits))
        for name, expected in pairs:
            actual = snapshot[name]
            if actual != expected:
                raise CheckerError(f"{name} expected={expected} actual={actual}")

    # -- settlement ------------------------------------------------------------
    def record_response(self, uid: str, success: bool) -> None:
        """Book a writeback response that the independent model says matched."""
        if uid in self.completed:
            raise CheckerError(f"duplicate response for completed identity {uid}")
        if uid not in self.issued:
            if uid in self.accepted:
                raise CheckerError(f"response for identity {uid} that is not issued")
            if uid in self.offered:
                raise CheckerError(f"response for offered identity {uid} that is not accepted")
            raise CheckerError(f"response for unknown identity {uid}")
        if success:
            self.issued.remove(uid)
            self.completed.add(uid)
        else:
            self.issued.remove(uid)

    def record_flush(self, uids: tuple[str, ...] | list[str]) -> None:
        for uid in uids:
            if uid not in self.accepted:
                raise CheckerError(f"flush of unknown identity {uid}")
            if uid in self.completed:
                raise CheckerError(f"flush of completed identity {uid}")
            if uid in self.cancelled:
                raise CheckerError(f"duplicate flush of identity {uid}")
            if uid in self.issued:
                self.issued.remove(uid)
            self.cancelled.add(uid)

    def outstanding(self) -> tuple[str, ...]:
        return tuple(
            uid
            for uid in self.accepted
            if uid not in self.completed and uid not in self.cancelled
        )

    def summary(self) -> dict[str, tuple[str, ...]]:
        return {
            "offered": tuple(self.offered),
            "accepted": tuple(self.accepted),
            "issued": tuple(self.issued),
            "completed": tuple(sorted(self.completed)),
            "cancelled": tuple(sorted(self.cancelled)),
            "outstanding": self.outstanding(),
        }

    def finish(self) -> None:
        outstanding = self.outstanding()
        if outstanding:
            raise CheckerError(
                "unsettled accepted identities: " + ", ".join(sorted(outstanding))
            )
