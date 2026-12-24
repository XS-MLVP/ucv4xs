"""Independent occupancy and lifecycle checker for IssueQueueVialu.

The checker keeps its own staging (2 slots) and fast (14 slots) model from the
input transaction history.  It predicts the combinational ``out_validNum`` and
``out_canAccept`` from that model before each comparison and never reads the
actual outputs to build the expectation.  Issue identity is observed from the
DUT because the response ports carry no uop tag: the accepted verification
contract locates responses by the observed issue order and timer value.

Open behaviour is kept explicit:

* the fast ``status_blocked`` reset value is unknown (OPEN-RESET-BLOCKED-01),
  so the checker does not predict which entry wins arbitration; it validates
  that an issued identity is a live, not-yet-issued entry.
* mixed-flag flush ordering is modelled from the documented ``robIdx``
  comparison and recorded as inferred; selftests use the confirmed same-flag
  subset.

The ledger records offered, accepted, rejected, completed, cancelled and
outstanding obligations by identity and refuses a normal finish when the
conservation equations do not hold.
"""

from dataclasses import dataclass, field
from typing import Any

from toffee import Scoreboard


class ContractError(RuntimeError):
    """Raised when an input is outside the documented legal transaction domain."""


class CheckerError(RuntimeError):
    """Raised when the observed behaviour contradict the independent model."""


def _int(values, name, default=0):
    value = values.get(name, default)
    if value is None:
        return default
    return int(value)


def identity_from_enq(values, port):
    prefix = f"enq{port}_bits_"
    return (
        _int(values, prefix + "robIdx_flag"),
        _int(values, prefix + "robIdx_value"),
        _int(values, prefix + "robIdx_isFormer"),
        _int(values, prefix + "uopIdx"),
    )


def identity_from_deq(values):
    prefix = "deq_bits_"
    return (
        _int(values, prefix + "robIdx_flag"),
        _int(values, prefix + "robIdx_value"),
        _int(values, prefix + "robIdx_isFormer"),
        _int(values, prefix + "uopIdx"),
    )


@dataclass
class Entry:
    identity: tuple
    port: int
    payload: dict[str, int] = field(default_factory=dict)
    issued: bool = False
    timer: int = 0


@dataclass
class Ledger:
    offered: int = 0
    accepted: int = 0
    rejected: int = 0
    completed: int = 0
    cancelled: int = 0
    issued: int = 0
    outstanding: set = field(default_factory=set)

    def offer(self, valid):
        if valid:
            self.offered += 1

    def accept(self, identity):
        self.accepted += 1
        self.outstanding.add(identity)

    def reject(self):
        self.rejected += 1

    def complete(self, identity):
        if identity not in self.outstanding:
            raise CheckerError(f"completed identity was never outstanding: {identity}")
        self.outstanding.discard(identity)
        self.completed += 1

    def cancel(self, identity):
        if identity not in self.outstanding:
            raise CheckerError(f"cancelled identity was never outstanding: {identity}")
        self.outstanding.discard(identity)
        self.cancelled += 1

    def mark_issued(self, identity):
        if identity not in self.outstanding:
            raise CheckerError(f"issued identity was never outstanding: {identity}")
        self.issued += 1

    def finish(self, require_empty=False):
        if self.offered != self.accepted + self.rejected:
            raise CheckerError(
                "offer conservation broken: "
                f"offered={self.offered} accepted={self.accepted} "
                f"rejected={self.rejected}"
            )
        if self.accepted != self.completed + self.cancelled + len(self.outstanding):
            raise CheckerError(
                "completion conservation broken: "
                f"accepted={self.accepted} completed={self.completed} "
                f"cancelled={self.cancelled} outstanding={len(self.outstanding)}"
            )
        if require_empty and self.outstanding:
            sample = sorted(self.outstanding)[:5]
            raise CheckerError(
                f"{len(self.outstanding)} unretired identities remain, e.g. {sample}"
            )
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "rejected": self.rejected,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "issued": self.issued,
            "outstanding": len(self.outstanding),
        }


class IssueQueueModel:
    """Independent staging/fast occupancy and response-lifecycle model."""

    def __init__(self):
        self.staging: list[Entry | None] = [None, None]
        self.fast: list[Entry | None] = [None for _ in range(14)]
        self.ledger = Ledger()
        self.last_issue = None
        self.unmatched_responses = 0
        self.inferred_flush_edges = 0

    def reset_state(self):
        self.staging = [None, None]
        self.fast = [None for _ in range(14)]
        self.last_issue = None

    def full_reset(self):
        self.reset_state()
        self.ledger = Ledger()
        self.unmatched_responses = 0
        self.inferred_flush_edges = 0

    def live(self):
        return [entry for entry in (*self.staging, *self.fast) if entry is not None]

    def find(self, identity):
        for entry in self.live():
            if entry.identity == identity:
                return entry
        return None

    def valid_num(self):
        return len(self.live())

    def fast_empty(self):
        return sum(1 for entry in self.fast if entry is None)

    def can_accept(self):
        return self.fast_empty() >= 2

    def transfers_this_edge(self):
        free = self.fast_empty()
        return (
            self.staging[0] is not None and free >= 1,
            self.staging[1] is not None and free >= 2,
        )

    def legal_offer(self, port, valid, flush):
        if not valid or flush:
            return True
        if self.staging[port] is None:
            return True
        return self.transfers_this_edge()[port]

    def _entry_payload(self, values, port):
        prefix = f"enq{port}_"
        return {
            name: _int(values, prefix + name)
            for name in values
            if name.startswith(prefix) and name != prefix + "valid"
        }

    def _apply_responses(self, values):
        for timer, tag in ((0, "is0"), (1, "is1")):
            success = _int(values, f"resp_{tag}_success")
            fail = _int(values, f"resp_{tag}_fail")
            if success and fail:
                raise ContractError(f"response {tag} asserts success and fail together")
            if not success and not fail:
                continue
            matches = [
                entry
                for entry in self.live()
                if entry.issued and entry.timer == timer
            ]
            if len(matches) != 1:
                self.unmatched_responses += 1
                raise CheckerError(
                    f"response {tag} (timer {timer}) matched {len(matches)} live "
                    f"issued entries; expected exactly one"
                )
            entry = matches[0]
            if success:
                for slots in (self.staging, self.fast):
                    for index, candidate in enumerate(slots):
                        if candidate is entry:
                            slots[index] = None
                self.ledger.complete(entry.identity)
            else:
                entry.issued = False
                entry.timer = 0

    def _flush_hit(self, entry, level, flag, value, is_former):
        e_flag, e_value, e_former = entry.identity[0], entry.identity[1], entry.identity[2]
        same = e_flag == flag and e_value == value
        if same and level and e_former == is_former:
            return True
        if same and (not e_former) and is_former:
            return True
        if e_flag == flag:
            return e_value > value
        self.inferred_flush_edges += 1
        return e_value <= value

    def _apply_flush(self, values):
        level = _int(values, "flush_level")
        flag = _int(values, "flush_robIdx_flag")
        value = _int(values, "flush_robIdx_value")
        is_former = _int(values, "flush_robIdx_isFormer")
        for slots in (self.staging, self.fast):
            for index, entry in enumerate(slots):
                if entry is not None and self._flush_hit(
                    entry, level, flag, value, is_former
                ):
                    slots[index] = None
                    self.ledger.cancel(entry.identity)

    def _apply_transfers(self, transfer_0, transfer_1):
        free = [index for index, entry in enumerate(self.fast) if entry is None]
        if transfer_0 and free:
            index = free[0]
            self.fast[index] = self.staging[0]
            self.staging[0] = None
        if transfer_1 and len(free) >= 2:
            index = free[-1]
            self.fast[index] = self.staging[1]
            self.staging[1] = None

    def _apply_enq(self, values):
        for port in (0, 1):
            valid = _int(values, f"enq{port}_valid")
            if not valid:
                continue
            if not self.legal_offer(port, valid, flush=False):
                raise ContractError(
                    f"enq{port} re-asserted while its staging slot is occupied "
                    "and not transferring"
                )
            entry = Entry(
                identity=identity_from_enq(values, port),
                port=port,
                payload=self._entry_payload(values, port),
            )
            self.staging[port] = entry
            self.ledger.accept(entry.identity)

    def _apply_issue(self, live_before, values):
        if not _int(values, "deq_valid"):
            return
        identity = identity_from_deq(values)
        entry = None
        for candidate in live_before:
            if candidate.identity == identity:
                entry = candidate
                break
        if entry is None:
            raise CheckerError(f"issued identity {identity} is not a live entry")
        if entry.issued:
            raise CheckerError(f"identity {identity} issued twice without release")
        entry.issued = True
        entry.timer = 0
        self.last_issue = identity
        self.ledger.mark_issued(identity)

    def step(self, values, scoreboard: Scoreboard):
        if _int(values, "reset"):
            for entry in self.live():
                self.ledger.cancel(entry.identity)
            self.reset_state()
            scoreboard.check(
                expected={"valid_num": 0, "can_accept": 1},
                actual={
                    "valid_num": _int(values, "valid_num"),
                    "can_accept": _int(values, "can_accept"),
                },
            )
            return

        scoreboard.check(
            expected={
                "valid_num": self.valid_num(),
                "can_accept": int(self.can_accept()),
            },
            actual={
                "valid_num": _int(values, "valid_num"),
                "can_accept": _int(values, "can_accept"),
            },
        )

        live_before = list(self.live())
        for port in (0, 1):
            self.ledger.offer(_int(values, f"enq{port}_valid"))
        self._apply_responses(values)

        flush = _int(values, "flush_valid")
        if flush:
            for port in (0, 1):
                if _int(values, f"enq{port}_valid"):
                    self.ledger.reject()
            self._apply_flush(values)
        else:
            transfer_0, transfer_1 = self.transfers_this_edge()
            self._apply_transfers(transfer_0, transfer_1)
            self._apply_enq(values)

        for entry in self.live():
            if entry.issued:
                entry.timer = min(entry.timer + 1, 3)

        self._apply_issue(live_before, values)

    def finish(self, require_empty=False):
        return self.ledger.finish(require_empty=require_empty)

    def summary(self):
        return {
            "valid_num": self.valid_num(),
            "fast_empty": self.fast_empty(),
            "staging": [entry.identity if entry else None for entry in self.staging],
            "fast": [entry.identity if entry else None for entry in self.fast],
            "inferred_flush_edges": self.inferred_flush_edges,
            "unmatched_responses": self.unmatched_responses,
        }


__all__ = [
    "CheckerError",
    "ContractError",
    "Entry",
    "IssueQueueModel",
    "Ledger",
    "identity_from_deq",
    "identity_from_enq",
]
