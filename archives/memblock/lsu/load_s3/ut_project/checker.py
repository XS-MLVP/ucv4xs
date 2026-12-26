"""Independent comparison and completion-obligation checker for LoadUnitS3.

The checker compares immutable snapshots against expected values computed from
the independent input history/semantics (never from DUT outputs), and tracks
per-identity offered/cancelled/completed/outstanding obligations for the
valid-only extracted interface and the fastReplay ready handshake.  Comparison
uses Toffee Scoreboard.check for contextual mismatch reporting; obligations
are kept separately so a dropped, duplicate, or incomplete response is reported
at its own checkpoint instead of being hidden by a setup error.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import Scoreboard

from env.monitor import CycleSnapshot
from env.semantics import (
    derived_inputs,
    expected_comb_outputs,
    head,
    inp,
    out,
)


class CheckerError(AssertionError):
    """Base checker failure."""


class MissingExpectedFieldError(CheckerError):
    """The actual snapshot lacks a field required by the expected mapping."""


class UnknownActualValueError(CheckerError):
    """The actual snapshot field is unknown (X/Z) and cannot be compared."""


class ResponseObligationError(CheckerError):
    """Base class for completion/response obligation failures."""


class DroppedResponseError(ResponseObligationError):
    """An expected completion response was not observed at its checkpoint."""


class UnexpectedResponseError(ResponseObligationError):
    """A response was observed without a pending offered obligation."""


class DuplicateResponseError(ResponseObligationError):
    """The same identity produced a duplicate response."""


class IncompleteObligationError(ResponseObligationError):
    """Outstanding offered transactions remain at finish."""


@dataclass
class Obligation:
    identity: tuple
    tick: int
    payload: dict[str, int] | None = None


@dataclass
class ObligationTracker:
    """Per-identity offered/cancelled/completed/outstanding accounting."""

    name: str
    offered: int = 0
    cancelled: int = 0
    completed: int = 0
    pending: dict[tuple, Obligation] = field(default_factory=dict)

    def offer(
        self,
        identity: tuple,
        *,
        tick: int,
        completion_expected: bool,
        payload: Mapping[str, int] | None = None,
    ) -> None:
        self.offered += 1
        if completion_expected:
            if identity in self.pending:
                raise DuplicateResponseError(
                    f"{self.name}: identity {identity} offered again while outstanding"
                )
            self.pending[identity] = Obligation(
                identity=identity,
                tick=tick,
                payload=dict(payload) if payload is not None else None,
            )
        else:
            self.cancelled += 1

    def complete(self, identity: tuple) -> Obligation:
        obligation = self.pending.pop(identity, None)
        if obligation is None:
            raise DuplicateResponseError(
                f"{self.name}: unexpected or duplicate response for identity {identity}"
            )
        self.completed += 1
        return obligation

    def cancel(self, identity: tuple) -> None:
        obligation = self.pending.pop(identity, None)
        if obligation is not None:
            self.cancelled += 1

    def outstanding(self) -> int:
        return len(self.pending)

    def finish(self) -> None:
        if self.pending:
            detail = ", ".join(repr(key) for key in list(self.pending)[:8])
            raise IncompleteObligationError(
                f"{self.name}: {len(self.pending)} outstanding obligations at finish: {detail}"
            )

    def counters(self) -> dict[str, int]:
        return {
            "offered": self.offered,
            "cancelled": self.cancelled,
            "completed": self.completed,
            "outstanding": self.outstanding(),
        }


@dataclass
class FastReplayTracker:
    """Observed fastReplay valid/ready acceptance accounting."""

    offered: int = 0
    accepted: int = 0
    backpressured: int = 0

    def record(self, *, valid: int, ready: int) -> None:
        if valid:
            self.offered += 1
            if ready:
                self.accepted += 1
            else:
                self.backpressured += 1

    def finish(self) -> None:
        # fastReplay has no separate completion channel in this extracted DUT;
        # acceptance is terminal and backpressure is legal.  No pending state.
        return None

    def counters(self) -> dict[str, int]:
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "backpressured": self.backpressured,
        }


class LoadUnitS3Checker:
    """Independent snapshot comparison and lifecycle obligation checker."""

    def __init__(self, *, coverage: Any = None) -> None:
        self.coverage = coverage
        self._scoreboards: dict[str, Scoreboard] = {}
        self.pipeout = ObligationTracker("pipeout")
        self.fast_replay = FastReplayTracker()
        self.checks_passed = 0
        self.cycles_observed = 0
        self.first_capture_seen = False
        self._expected_pipeout_bits: dict[str, int] | None = None

    def scoreboard(self, checkpoint: str) -> Scoreboard:
        board = self._scoreboards.get(checkpoint)
        if board is None:
            board = Scoreboard(f"loadunits3.{checkpoint}")
            self._scoreboards[checkpoint] = board
        return board

    def check(
        self,
        *,
        checkpoint: str,
        expected: Mapping[str, Any],
        actual: Mapping[str, Any],
    ) -> None:
        expected = dict(expected)
        if not expected:
            raise CheckerError(f"{checkpoint}: expected mapping must not be empty")
        actual_subset: dict[str, Any] = {}
        for name, exp_value in expected.items():
            if exp_value is None:
                raise CheckerError(f"{checkpoint}: expected field {name} is None/unknown")
            if name not in actual:
                raise MissingExpectedFieldError(
                    f"{checkpoint}: actual snapshot missing expected field {name}"
                )
            act_value = actual[name]
            if act_value is None:
                raise UnknownActualValueError(
                    f"{checkpoint}: actual field {name} is unknown (X/Z)"
                )
            actual_subset[name] = act_value
        self.scoreboard(checkpoint).check(expected=expected, actual=actual_subset)
        self.checks_passed += 1

    def check_comb(
        self,
        snapshot: CycleSnapshot,
        expected: Mapping[str, Any],
        *,
        checkpoint: str = "C-COMB",
    ) -> None:
        if snapshot.kind not in ("comb", "edge"):
            raise CheckerError(f"unexpected snapshot kind {snapshot.kind!r}")
        self.check(checkpoint=checkpoint, expected=expected, actual=snapshot.outputs)

    def check_edge(
        self,
        snapshot: CycleSnapshot,
        expected: Mapping[str, Any],
        *,
        checkpoint: str = "C-REG",
    ) -> None:
        if snapshot.kind != "edge":
            raise CheckerError(f"edge check requires edge snapshot, got {snapshot.kind!r}")
        self.check(checkpoint=checkpoint, expected=expected, actual=snapshot.outputs)

    def check_held_pipeout_bits(
        self,
        snapshot: CycleSnapshot,
        *,
        checkpoint: str = "C-REG.pipeout_bits_hold",
    ) -> None:
        """Verify comb/idle/reset snapshots still hold the last captured bits."""
        if self._expected_pipeout_bits is None:
            return
        self.check(
            checkpoint=checkpoint,
            expected=self._expected_pipeout_bits,
            actual=snapshot.outputs,
        )

    def _identity(self, inputs: Mapping[str, Any]) -> tuple:
        return (
            head(inputs, "uop_robIdx_flag"),
            head(inputs, "uop_robIdx_value"),
            head(inputs, "uop_robIdx_isFormer"),
            head(inputs, "entrance"),
            head(inputs, "vaddr"),
        )

    def observe_cycle(
        self,
        comb_snapshot: CycleSnapshot,
        edge_snapshot: CycleSnapshot,
        *,
        compare_pipeout: bool = True,
    ) -> dict[str, int]:
        """Record offer/response obligations for one comb -> edge cycle.

        The input snapshot is the source of offered/cancelled decisions; the
        edge snapshot is the source of the registered pipeOut response.  All
        channels are already captured in the immutable snapshots before state
        is updated.
        """
        if comb_snapshot.kind != "comb" or edge_snapshot.kind != "edge":
            raise CheckerError("observe_cycle requires a comb snapshot followed by an edge snapshot")
        d = derived_inputs(comb_snapshot.inputs)
        identity = self._identity(comb_snapshot.inputs)
        exp_all = expected_comb_outputs(comb_snapshot.inputs)
        current_pipeout_bits = {
            name: value
            for name, value in exp_all.items()
            if name.startswith("io_pipeOut_bits_")
        }
        if d["pipe_in_valid"]:
            expected_pipeout_bits: dict[str, int] | None = current_pipeout_bits
            self._expected_pipeout_bits = dict(current_pipeout_bits)
        else:
            expected_pipeout_bits = self._expected_pipeout_bits
        if compare_pipeout and expected_pipeout_bits is not None:
            # R-REG-001/R-CONCAT-001: bits update on every pipeIn_valid=1 edge
            # (including kill/cancel) and hold on idle edges; never leak tail.
            self.check(
                checkpoint="C-REG.pipeout_bits",
                expected=expected_pipeout_bits,
                actual=edge_snapshot.outputs,
            )
        if d["pipe_in_valid"]:
            if d["pipe_out_valid_next"]:
                expected = exp_all
                payload = {
                    name: value
                    for name, value in expected.items()
                    if name.startswith("io_pipeOut_bits_")
                }
                payload["io_pipeOut_valid"] = 1
                self.pipeout.offer(
                    identity,
                    tick=comb_snapshot.tick,
                    completion_expected=True,
                    payload=payload,
                )
            else:
                self.pipeout.offer(
                    identity,
                    tick=comb_snapshot.tick,
                    completion_expected=False,
                )
        fast_replay_valid = out(comb_snapshot.outputs, "io_fastReplay_valid")
        self.fast_replay.record(
            valid=fast_replay_valid, ready=d["fast_replay_ready"]
        )
        actual_valid = out(edge_snapshot.outputs, "io_pipeOut_valid")
        if self.pipeout.pending:
            if len(self.pipeout.pending) != 1:
                raise ResponseObligationError(
                    f"expected exactly one pending pipeOut obligation, got {len(self.pipeout.pending)}"
                )
            pending_identity, obligation = next(iter(self.pipeout.pending.items()))
            if actual_valid == 0:
                raise DroppedResponseError(
                    f"C-REG: identity {pending_identity} offered a completion obligation "
                    "but io_pipeOut_valid=0 at the following edge"
                )
            if compare_pipeout and obligation.payload is not None:
                self.check(
                    checkpoint="C-REG.pipeout",
                    expected=obligation.payload,
                    actual=edge_snapshot.outputs,
                )
            self.pipeout.complete(pending_identity)
        else:
            if actual_valid == 1:
                raise UnexpectedResponseError(
                    "C-REG: io_pipeOut_valid=1 without a pending offered completion "
                    "obligation (duplicate or unexpected response)"
                )
        if d["pipe_in_valid"]:
            self.first_capture_seen = True
        self.cycles_observed += 1
        return d

    def finish(self) -> dict[str, Any]:
        self.pipeout.finish()
        self.fast_replay.finish()
        return {
            "pipeout": self.pipeout.counters(),
            "fast_replay": self.fast_replay.counters(),
            "checks_passed": self.checks_passed,
            "cycles_observed": self.cycles_observed,
        }


__all__ = [
    "CheckerError",
    "MissingExpectedFieldError",
    "UnknownActualValueError",
    "ResponseObligationError",
    "DroppedResponseError",
    "UnexpectedResponseError",
    "DuplicateResponseError",
    "IncompleteObligationError",
    "Obligation",
    "ObligationTracker",
    "FastReplayTracker",
    "LoadUnitS3Checker",
];
