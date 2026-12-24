"""Independent checker and per-identity ledger for the Trace environment.

The checker consumes the monitor's immutable snapshots and the reference
model's expected snapshots.  It compares every pcMem/encoder slot and the
registered ``rob.commit`` through Toffee's direct ``Scoreboard.check`` path,
then records the observed group identities.  A group is completed only after it
has been seen on both pcMem and encoder; unfinished accepted groups make
``finish_check`` fail instead of being silently dropped.
"""

from __future__ import annotations

from toffee import Scoreboard

from .transactions import ExpectedCycle, OutputCycle, TraceGroup


class TraceCheckerError(RuntimeError):
    """Raised for an environment/checker invariant problem."""


class TraceIncompleteError(RuntimeError):
    """Raised when accepted Trace groups are still outstanding at finish."""


class TraceLedger:
    """Track offered/accepted/completed/cancelled/outstanding group identities."""

    def __init__(self) -> None:
        self.offered_blocks = 0
        self.accepted: dict[int, TraceGroup] = {}
        self.pc_seen: set[int] = set()
        self.encoder_seen: set[int] = set()
        self.cancelled: set[int] = set()

    def record_offered(self, blocks) -> None:
        self.offered_blocks += sum(1 for block in blocks if block.valid)

    def record_accepted(self, groups) -> None:
        for group in groups:
            if group.group_id in self.accepted:
                raise TraceCheckerError(
                    f"duplicate accepted group identity {group.group_id}"
                )
            self.accepted[group.group_id] = group

    def mark_pc(self, group_ids) -> None:
        for group_id in group_ids:
            if group_id is not None:
                if group_id not in self.accepted:
                    raise TraceCheckerError(
                        f"pcMem observed unknown group identity {group_id}"
                    )
                self.pc_seen.add(group_id)

    def mark_encoder(self, group_ids) -> None:
        for group_id in group_ids:
            if group_id is not None:
                if group_id not in self.accepted:
                    raise TraceCheckerError(
                        f"encoder observed unknown group identity {group_id}"
                    )
                self.encoder_seen.add(group_id)

    def cancel_outstanding(self) -> None:
        """Mark accepted-but-unfinished groups as reset-cancelled."""
        for group_id in self.outstanding_ids():
            self.cancelled.add(group_id)

    def reset(self) -> None:
        """Forget all group identities after a reset drops in-flight work.

        The reference model restarts its local group identity counter at reset,
        so the ledger must also forget the previous accepted/seen identities to
        avoid colliding with the re-used identifiers.  ``offered_blocks`` stays
        cumulative as an emission counter.
        """
        self.accepted.clear()
        self.pc_seen.clear()
        self.encoder_seen.clear()
        self.cancelled.clear()

    def accepted_ids(self) -> set[int]:
        """Accepted obligations, independent of driver return or completion."""
        return set(self.accepted)

    def responded_ids(self) -> set[int]:
        """Identities actually observed on at least one output side."""
        return self.pc_seen | self.encoder_seen

    def completed_ids(self) -> set[int]:
        return self.pc_seen & self.encoder_seen

    def outstanding_ids(self) -> set[int]:
        return set(self.accepted) - self.completed_ids() - self.cancelled

    def finish_check(self) -> None:
        outstanding = self.outstanding_ids()
        if outstanding:
            details = ", ".join(str(group_id) for group_id in sorted(outstanding))
            raise TraceIncompleteError(
                "Trace groups accepted but not completed on both pcMem and "
                f"encoder: {details}"
            )
        unknown = (self.pc_seen | self.encoder_seen) - set(self.accepted)
        if unknown:
            raise TraceCheckerError(
                "observed group identities without acceptance: "
                + ", ".join(str(group_id) for group_id in sorted(unknown))
            )


class TraceChecker:
    """Compare one expected pre-edge snapshot with the actual monitor snapshot."""

    def __init__(self) -> None:
        self.scoreboard = Scoreboard("Trace.envcheck")
        self.ledger = TraceLedger()
        self.cycles_checked = 0

    def check_cycle(self, expected: ExpectedCycle, actual: OutputCycle) -> None:
        if expected.tick != actual.tick:
            raise TraceCheckerError(
                f"snapshot tick mismatch: expected={expected.tick}, "
                f"actual={actual.tick}"
            )
        for index in range(3):
            self.scoreboard.check(
                expected=dict(expected.pcMem[index]),
                actual=dict(actual.pcMem[index]),
            )
            self.scoreboard.check(
                expected=dict(expected.encoder[index]),
                actual=dict(actual.encoder[index]),
            )
        self.scoreboard.check(
            expected={"commit": expected.commit},
            actual={"commit": actual.commit},
        )
        self.ledger.mark_pc(expected.pc_groups)
        self.ledger.mark_encoder(expected.enc_groups)
        self.cycles_checked += 1

    def finish_check(self) -> None:
        self.ledger.finish_check()


__all__ = [
    "TraceCheckerError",
    "TraceIncompleteError",
    "TraceLedger",
    "TraceChecker",
]
