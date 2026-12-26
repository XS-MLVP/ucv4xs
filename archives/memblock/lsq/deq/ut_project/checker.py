"""Independent checker and obligation ledger for DeqModule.

The checker compares every cycle's observed top-level outputs against the
independent reference model (model.py) through Toffee's Scoreboard.check(),
compares payload only when the corresponding channel is valid, and records
offered/accepted/completed/cancelled/outstanding obligations by identity.
It never reads DUT internals or uses actual outputs to form expected values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import Scoreboard

from model import DeqReferenceModel, ModelEvent, ModelResult
from transactions import DeqInputs

__all__ = [
    "DeqCheckerError",
    "ObligationError",
    "DuplicateCompletionError",
    "DuplicateResponseError",
    "ZeroAcceptError",
    "OutstandingObligationError",
    "Obligation",
    "LedgerEvent",
    "ObligationLedger",
    "DeqChecker",
]


class DeqCheckerError(AssertionError):
    """Base class for checker/ledger failures."""


class ObligationError(DeqCheckerError):
    """Illegal obligation state transition."""


class DuplicateCompletionError(ObligationError):
    """A response/completion was observed for an already completed identity."""


class DuplicateResponseError(ObligationError):
    """A second response was observed for the same accepted obligation."""


class ZeroAcceptError(ObligationError):
    """A required offered/accepted obligation never occurred."""


class OutstandingObligationError(ObligationError):
    """Accepted/offered obligations remain unsettled at finish."""


@dataclass
class Obligation:
    uid: str
    kind: str
    state: str = "offered"  # offered | accepted | completed | cancelled
    identity: Mapping[str, Any] = field(default_factory=dict)
    responses: int = 0
    details: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LedgerEvent:
    """Immutable record of one applied obligation transition/event."""

    tick: int
    action: str
    kind: str
    uid: str
    identity: Mapping[str, Any]
    state_after: str


class ObligationLedger:
    """Per-identity offered/accepted/completed/cancelled/outstanding ledger."""

    def __init__(self) -> None:
        self._records: dict[str, Obligation] = {}
        self.history: list[LedgerEvent] = []
        self.current_tick = 0
        self.offered = 0
        self.accepted = 0
        self.completed = 0
        self.cancelled = 0
        self.responses = 0

    def record(self, uid: str) -> Obligation:
        return self._get(uid)

    def state_of(self, uid: str) -> str:
        return self._get(uid).state

    def uids(self) -> tuple[str, ...]:
        return tuple(self._records)

    def history_for(self, uid: str) -> tuple[LedgerEvent, ...]:
        return tuple(event for event in self.history if event.uid == uid)

    def history_since(self, index: int) -> tuple[LedgerEvent, ...]:
        return tuple(self.history[index:])

    def _get(self, uid: str) -> Obligation:
        try:
            return self._records[uid]
        except KeyError as error:
            raise ObligationError(
                f"unknown obligation identity {uid!r}; known="
                f"{sorted(self._records)}"
            ) from error

    def offer(
        self, uid: str, kind: str, identity: Mapping[str, Any] | None = None
    ) -> Obligation:
        if not uid:
            raise ObligationError("obligation uid must be nonempty")
        if uid in self._records:
            raise ObligationError(f"duplicate offer for identity {uid!r}")
        record = Obligation(uid=uid, kind=kind, identity=dict(identity or {}))
        self._records[uid] = record
        self.offered += 1
        return record

    def accept(
        self, uid: str, identity: Mapping[str, Any] | None = None
    ) -> Obligation:
        record = self._get(uid)
        if record.state == "completed":
            raise DuplicateCompletionError(
                f"accept after completion for {uid!r} ({record.kind})"
            )
        if record.state == "cancelled":
            raise ObligationError(f"accept after cancel for {uid!r}")
        if record.state == "accepted":
            raise ObligationError(f"duplicate accept for {uid!r}")
        record.state = "accepted"
        if identity:
            record.identity.update(identity)
        self.accepted += 1
        return record

    def response(
        self, uid: str, identity: Mapping[str, Any] | None = None
    ) -> Obligation:
        record = self._get(uid)
        if record.state == "completed":
            raise DuplicateResponseError(
                f"response after completion for {uid!r} ({record.kind})"
            )
        if record.state == "cancelled":
            raise ObligationError(f"response after cancel for {uid!r}")
        if record.state != "accepted":
            raise ObligationError(
                f"response before accept for {uid!r}: state={record.state}"
            )
        if record.responses >= 1:
            raise DuplicateResponseError(
                f"duplicate response for {uid!r} ({record.kind})"
            )
        record.responses += 1
        if identity:
            record.identity.update(identity)
        self.responses += 1
        return record

    def complete(
        self, uid: str, identity: Mapping[str, Any] | None = None
    ) -> Obligation:
        record = self._get(uid)
        if record.state == "completed":
            raise DuplicateCompletionError(
                f"duplicate completion for {uid!r} ({record.kind})"
            )
        if record.state == "cancelled":
            raise ObligationError(f"completion after cancel for {uid!r}")
        if record.state == "offered":
            # Completion implies acceptance; record both transitions.
            record.state = "accepted"
            self.accepted += 1
        record.state = "completed"
        if identity:
            record.identity.update(identity)
        self.completed += 1
        return record

    def cancel(self, uid: str) -> Obligation:
        record = self._get(uid)
        if record.state == "completed":
            raise ObligationError(f"cancel after completion for {uid!r}")
        if record.state == "cancelled":
            return record
        record.state = "cancelled"
        self.cancelled += 1
        return record

    def apply(self, event: ModelEvent) -> None:
        if event.action == "offer":
            record = self.offer(event.uid, event.kind, event.identity)
        elif event.action == "accept":
            record = self.accept(event.uid, event.identity)
        elif event.action == "response":
            record = self.response(event.uid, event.identity)
        elif event.action == "complete":
            record = self.complete(event.uid, event.identity)
        elif event.action == "cancel":
            record = self.cancel(event.uid)
        else:
            raise ObligationError(f"unknown model event action: {event.action!r}")
        self.history.append(
            LedgerEvent(
                tick=self.current_tick,
                action=event.action,
                kind=record.kind,
                uid=event.uid,
                identity=dict(event.identity),
                state_after=record.state,
            )
        )

    def outstanding(self) -> tuple[Obligation, ...]:
        return tuple(
            record
            for record in self._records.values()
            if record.state in ("offered", "accepted")
        )

    def counts(self) -> dict[str, int]:
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "outstanding": len(self.outstanding()),
        }

    def assert_settled(
        self,
        *,
        require_offer: bool = False,
        require_accept: bool = False,
    ) -> dict[str, int]:
        if require_offer and self.offered == 0:
            raise ZeroAcceptError("zero offered obligations were recorded")
        if require_accept and self.accepted == 0:
            raise ZeroAcceptError("zero accepted obligations were recorded")
        pending = self.outstanding()
        if pending:
            detail = ", ".join(
                f"{item.uid}({item.kind},{item.state})" for item in pending
            )
            raise OutstandingObligationError(
                f"{len(pending)} outstanding obligation(s): {detail}"
            )
        return self.counts()


# Fields always compared even when a channel is invalid.
_ALWAYS_COMPARE = {
    "uncache_req": ("valid",),
    "dcache": ("req_valid", "resp_ready"),
    "sbuffer_req0": ("valid",),
    "sbuffer_req1": ("valid",),
    "writeback": ("valid",),
    "exception_info": ("valid",),
}

_VALID_KEY = {
    "uncache_req": "valid",
    "dcache": "req_valid",
    "sbuffer_req0": "valid",
    "sbuffer_req1": "valid",
    "writeback": "valid",
    "exception_info": "valid",
}


class DeqChecker:
    """Cycle-by-cycle comparator + obligation ledger using Toffee Scoreboard."""

    def __init__(
        self,
        model: DeqReferenceModel | None = None,
        *,
        name: str = "DeqModule",
    ) -> None:
        self.model = model or DeqReferenceModel()
        self.scoreboard = Scoreboard(name)
        self.ledger = ObligationLedger()
        self.checked_cycles = 0
        self.last_result: ModelResult | None = None
        self.last_snapshot: Any = None
        self.last_events: tuple[ModelEvent, ...] = ()

    def reset_model(self) -> None:
        self.model.reset()

    def check_cycle(self, snapshot: Any) -> ModelResult:
        """Compare one posedge snapshot and apply its obligation events."""
        result = self.model.step(snapshot.inputs)
        expected, actual = self.build_comparison(
            result.outputs, snapshot.outputs
        )
        for channel in sorted(expected):
            self.scoreboard.check(
                expected={channel: expected[channel]},
                actual={channel: actual[channel]},
            )
        self.ledger.current_tick = int(
            getattr(snapshot, "tick", self.ledger.current_tick)
        )
        for event in result.events:
            self.ledger.apply(event)
        self.checked_cycles += 1
        self.last_result = result
        self.last_snapshot = snapshot
        self.last_events = result.events
        return result

    @staticmethod
    def build_comparison(
        expected_outputs: Mapping[str, Mapping[str, int]],
        actual_outputs: Mapping[str, Mapping[str, int]],
    ) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, int]]]:
        """Select the fields that must be compared for this cycle.

        Control/valid/side-effect outputs are compared every cycle.  Payload
        fields are compared when the model expects the channel valid; payload
        while invalid is not constrained by the candidate specification.
        """
        expected: dict[str, dict[str, int]] = {}
        actual: dict[str, dict[str, int]] = {}
        for channel, exp_fields in expected_outputs.items():
            act_fields = actual_outputs.get(channel)
            if act_fields is None:
                raise DeqCheckerError(f"snapshot missing output channel {channel}")
            always = _ALWAYS_COMPARE.get(channel)
            if always is None:
                keys = tuple(exp_fields)
            else:
                valid_key = _VALID_KEY[channel]
                keys = list(always)
                if exp_fields.get(valid_key, 0):
                    keys.extend(
                        key for key in exp_fields if key not in always
                    )
            exp_sub: dict[str, int] = {}
            act_sub: dict[str, int] = {}
            for key in keys:
                if key not in exp_fields:
                    raise DeqCheckerError(
                        f"model expected output missing {channel}.{key}"
                    )
                if key not in act_fields:
                    raise DeqCheckerError(
                        f"snapshot actual output missing {channel}.{key}"
                    )
                exp_sub[key] = exp_fields[key]
                act_sub[key] = act_fields[key]
            expected[channel] = exp_sub
            actual[channel] = act_sub
        return expected, actual

    def finish(
        self,
        *,
        timeout_cycles: int = 1,
        observe_cycles: int = 0,
        require_offer: bool = False,
        require_accept: bool = False,
    ) -> dict[str, int]:
        """Validate obligation conservation after bounded observation."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        return self.ledger.assert_settled(
            require_offer=require_offer,
            require_accept=require_accept,
        )
