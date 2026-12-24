"""Independent comparison helpers for the Rob environment.

The checker compares environment snapshots against expectations built from the
offered request history and the confirmed acceptance/commit rules.  It never
reads DUT internal state to construct an expected value, and never copies the
RTL boundary expression: the fixed configuration thresholds below come from the
documented design (160 entries, 153 enqueue limit, 145 dispatch limit).

The expected helpers intentionally cover both a simple fixed answer (one head
entry) and a property-style threshold/block model, so closing the optional model
stage cannot remove the independent comparison obligation.
"""

from __future__ import annotations

from toffee import Scoreboard

from suites.backend.ctrl.testbenches.rob.transactions import AcceptSnapshot, CommitSnapshot

ENQ_CAPACITY = 160
ENQ_ACCEPT_LIMIT = 153      # 0x99 general enqueue threshold
ENQ_DISPATCH_LIMIT = 145    # 0x91 dispatch threshold
COMMIT_SLOT_COUNT = 8
FTQ_PTR_MAX = 63


class RobChecker:
    """Scoreboard-backed comparisons for acceptance and commit snapshots."""

    def __init__(self) -> None:
        self.accept_scoreboard = Scoreboard("rob.accept")
        self.commit_scoreboard = Scoreboard("rob.commit")

    def check_accept(self, *, expected: AcceptSnapshot, actual: AcceptSnapshot) -> None:
        self.accept_scoreboard.check(
            expected=expected.as_dict(),
            actual=actual.as_dict(),
        )

    def check_commit(self, *, expected: CommitSnapshot, actual: CommitSnapshot) -> None:
        self.commit_scoreboard.check(
            expected=expected.as_dict(),
            actual=actual.as_dict(),
        )

    def check_commit_identity(self, *, expected: CommitSnapshot,
                              actual: CommitSnapshot) -> None:
        self.commit_scoreboard.check(
            expected=expected.identity_dict(),
            actual=actual.identity_dict(),
        )


def _blocked_flag(blocked: bool | int) -> int:
    if isinstance(blocked, bool):
        return int(blocked)
    if not isinstance(blocked, int):
        raise TypeError(f"blocked must be bool/0/1, got {type(blocked).__name__}")
    if blocked not in (0, 1):
        raise ValueError(f"blocked={blocked} must be 0/1")
    return blocked


def expected_accept(*, empty_rob: bool | None = None,
                    entry_count: int | None = None,
                    blocked: bool | int = False) -> AcceptSnapshot:
    """Independent acceptance expectation for the documented global condition.

    ``entry_count`` is the number of valid ROB entries before the request.  The
    general enqueue threshold is 153 and the dispatch threshold is 145; both are
    fixed documented configuration values, not read from the live DUT.  The
    legacy ``empty_rob`` keyword maps to an empty ROB (0) or a full/threshold
    ROB (153), so existing negative controls keep asking for the opposite
    expectation.
    """
    blocked_flag = _blocked_flag(blocked)
    if entry_count is None:
        if empty_rob is None:
            entry_count = 0
        else:
            entry_count = 0 if empty_rob else ENQ_ACCEPT_LIMIT
    if isinstance(entry_count, bool) or not isinstance(entry_count, int):
        raise TypeError(f"entry_count must be an int, got {type(entry_count).__name__}")
    if not 0 <= entry_count <= ENQ_CAPACITY:
        raise ValueError(
            f"entry_count={entry_count} outside [0, {ENQ_CAPACITY}]"
        )

    can_accept = int(not blocked_flag and entry_count < ENQ_ACCEPT_LIMIT)
    can_dispatch = int(not blocked_flag and entry_count < ENQ_DISPATCH_LIMIT)
    return AcceptSnapshot(
        can_accept=can_accept,
        can_accept_for_dispatch=can_dispatch,
        is_empty=int(entry_count == 0),
    )


def expected_commit(*, rob_idx: int, ftq_idx: int = 0) -> CommitSnapshot:
    """Independent expectation for a single completed entry at the head."""
    if not 0 <= rob_idx <= 159:
        raise ValueError(f"rob_idx={rob_idx} outside [0, 159]")
    if not 0 <= ftq_idx <= FTQ_PTR_MAX:
        raise ValueError(f"ftq_idx={ftq_idx} outside [0, {FTQ_PTR_MAX}]")
    valid = [0] * COMMIT_SLOT_COUNT
    valid[0] = 1
    rob_idx_values = [0] * COMMIT_SLOT_COUNT
    rob_idx_values[0] = rob_idx
    ftq_idx_values = [0] * COMMIT_SLOT_COUNT
    ftq_idx_values[0] = ftq_idx
    return CommitSnapshot(
        is_commit=1,
        valid=tuple(valid),
        rob_idx=tuple(rob_idx_values),
        ftq_idx=tuple(ftq_idx_values),
    )


def expected_commit_empty() -> CommitSnapshot:
    """Independent expectation for an empty ROB: commit mode idle with no valid slot.

    In RTL ``out_commits_isCommit`` is ``~state & ~blockCommit`` (commit mode,
    not walking and not blocked); an empty ROB has all ``commitValid`` slots 0.
    """
    zeros = tuple(0 for _ in range(COMMIT_SLOT_COUNT))
    return CommitSnapshot(is_commit=1, valid=zeros, rob_idx=zeros, ftq_idx=zeros)


def expected_commit_sequence(*, rob_indices, ftq_indices=None,
                             only_one: bool = False) -> CommitSnapshot:
    """Independent expectation for an in-order prefix of commit slots.

    Slots are filled from slot 0 in ROB order.  ``only_one`` models the
    documented single-commit constraint by keeping only slot 0.  Identities come
    from the supplied input history, never from the DUT response.
    """
    rob_indices = list(rob_indices)
    if not rob_indices:
        return expected_commit_empty()
    if len(rob_indices) > COMMIT_SLOT_COUNT:
        raise ValueError(
            f"at most {COMMIT_SLOT_COUNT} commit slots, got {len(rob_indices)}"
        )
    if ftq_indices is None:
        ftq_indices = [0] * len(rob_indices)
    else:
        ftq_indices = list(ftq_indices)
        if len(ftq_indices) != len(rob_indices):
            raise ValueError("rob_indices and ftq_indices must have equal length")
    if only_one:
        rob_indices = rob_indices[:1]
        ftq_indices = ftq_indices[:1]

    valid = [0] * COMMIT_SLOT_COUNT
    rob_values = [0] * COMMIT_SLOT_COUNT
    ftq_values = [0] * COMMIT_SLOT_COUNT
    for slot, (rob_idx, ftq_idx) in enumerate(zip(rob_indices, ftq_indices)):
        if not 0 <= rob_idx <= 159:
            raise ValueError(f"rob_idx[{slot}]={rob_idx} outside [0, 159]")
        if not 0 <= ftq_idx <= FTQ_PTR_MAX:
            raise ValueError(f"ftq_idx[{slot}]={ftq_idx} outside [0, {FTQ_PTR_MAX}]")
        valid[slot] = 1
        rob_values[slot] = rob_idx
        ftq_values[slot] = ftq_idx
    return CommitSnapshot(
        is_commit=1,
        valid=tuple(valid),
        rob_idx=tuple(rob_values),
        ftq_idx=tuple(ftq_values),
    )


__all__ = [
    "ENQ_ACCEPT_LIMIT",
    "ENQ_CAPACITY",
    "ENQ_DISPATCH_LIMIT",
    "RobChecker",
    "expected_accept",
    "expected_commit",
    "expected_commit_empty",
    "expected_commit_sequence",
]
