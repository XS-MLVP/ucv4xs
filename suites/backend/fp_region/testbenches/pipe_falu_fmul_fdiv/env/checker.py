"""Independent checker for the ``IssuePipeFaluFmulFdiv`` environment.

The checker never reads DUT internals to build its expected value.  It is built
from the *input history* (the uops the environment offered) and a small set of
protocol invariants, and it compares them against the same immutable snapshot
the coverage path consumes.

Checks implemented here:

* identity: an ``ex0.observe`` valid event must match an offered uop's
  ``robIdx``/``uopIdx`` (C-ENTRY/C-PIPE);
* response exclusivity: fail/success are never both asserted, and success is
  never asserted together with a source-cancel, per response stage
  (C-RESPONSE);
* completion: every offered uop that was not cancelled must eventually be
  observed at ``ex0`` within the caller's bounded window (completion budgeting).

Per-identity writeback-vs-cancel attribution and numeric FP correctness are
left to the functional stages where the oracle exists.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping


class CheckerError(AssertionError):
    """Raised when the environment observation violates a checked contract."""


@dataclass(frozen=True)
class OfferedUop:
    uid: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    uopIdx: int
    fuType: int
    opcode: int
    fpWen: int


def _get(flat: Mapping[str, int], key: str, default: int = 0) -> int:
    return int(flat.get(key, default))


def check_identity(expected: Mapping[str, int] | OfferedUop, actual: Mapping[str, int], *, where: str = "ex0") -> None:
    """Compare identity fields and raise on the first mismatch."""

    def field(source: Any, name: str) -> int:
        if isinstance(source, OfferedUop):
            return int(getattr(source, name))
        return _get(source, name)

    pairs = ("robIdx_flag", "robIdx_value", "robIdx_isFormer", "uopIdx")
    for name in pairs:
        want = field(expected, name)
        got = field(actual, f"{where}.ctrl.{name}")
        if want != got:
            raise CheckerError(
                f"identity mismatch at {where}: {name} expected={want} actual={got}"
            )


def check_response_exclusive(flat: Mapping[str, int]) -> None:
    """Raise if any response stage asserts contradictory outcomes."""

    for stage in ("is0", "is1", "ex0", "ex1"):
        fail = _get(flat, f"response.{stage}.fail")
        success = _get(flat, f"response.{stage}.success")
        cancel = any(_get(flat, f"response.{stage}.srcCancel_{lane}") for lane in range(3))
        if fail and success:
            raise CheckerError(f"{stage}: fail and success are both asserted")
        if success and cancel:
            raise CheckerError(f"{stage}: success asserted together with srcCancel")


class IssuePipeChecker:
    """Account offered uops against the observed ``ex0`` stream."""

    def __init__(self) -> None:
        self.offered: list[OfferedUop] = []
        self.pending: deque[OfferedUop] = deque()
        self.ex0_observed = 0
        self.rejected = 0
        self._uid = 0

    def record_offer(self, request: Any) -> OfferedUop:
        uop = OfferedUop(
            uid=self._uid,
            robIdx_flag=int(getattr(request, "robIdx_flag", 0)),
            robIdx_value=int(getattr(request, "robIdx_value", 0)),
            robIdx_isFormer=int(getattr(request, "robIdx_isFormer", 0)),
            uopIdx=int(getattr(request, "uopIdx", 0)),
            fuType=int(getattr(request, "fuType", 0)),
            opcode=int(getattr(request, "opcode", 0)),
            fpWen=int(getattr(request, "fpWen", 0)),
        )
        self._uid += 1
        self.offered.append(uop)
        self.pending.append(uop)
        return uop

    def observe(self, flat: Mapping[str, int]) -> None:
        check_response_exclusive(flat)
        if _get(flat, "ex0_observe.valid"):
            self._observe_ex0(flat)

    def _observe_ex0(self, flat: Mapping[str, int]) -> None:
        if not self.pending:
            raise CheckerError(
                "ex0.observe valid but no offered uop is pending (unexpected/duplicate ex0)"
            )
        actual = {
            "ex0.ctrl.robIdx_flag": _get(flat, "ex0_observe.ctrl.robIdx_flag"),
            "ex0.ctrl.robIdx_value": _get(flat, "ex0_observe.ctrl.robIdx_value"),
            "ex0.ctrl.robIdx_isFormer": _get(flat, "ex0_observe.ctrl.robIdx_isFormer"),
            "ex0.ctrl.uopIdx": _get(flat, "ex0_observe.ctrl.uopIdx"),
        }
        matched = None
        for uop in self.pending:
            try:
                check_identity(uop, actual, where="ex0")
            except CheckerError:
                continue
            matched = uop
            break
        if matched is None:
            head = self.pending[0]
            raise CheckerError(
                "ex0 identity does not match any pending uop: "
                f"observed robIdx_value={actual['ex0.ctrl.robIdx_value']} "
                f"uopIdx={actual['ex0.ctrl.uopIdx']}; oldest pending "
                f"robIdx_value={head.robIdx_value} uopIdx={head.uopIdx}"
            )
        self.pending.remove(matched)
        self.ex0_observed += 1

    def drop(self, uop: OfferedUop) -> None:
        """Withdraw one uop's ``ex0`` delivery obligation (flush hit / cancel).

        A uop rejected at entry by a confirmed flush rule, or terminated by an
        observed source-cancel, never reaches ``ex0``; it must not leave a
        dangling completion charge.  Dropping is idempotent and only removes the
        specific uop, never another pending identity.
        """

        try:
            self.pending.remove(uop)
        except ValueError:
            return

    def outstanding(self) -> int:
        return len(self.pending)

    def finish(self, *, require_complete: bool = True) -> None:
        if require_complete and self.pending:
            head = self.pending[0]
            raise CheckerError(
                f"{len(self.pending)} offered uop(s) never reached ex0; oldest "
                f"robIdx_value={head.robIdx_value} uopIdx={head.uopIdx}"
            )


__all__ = [
    "CheckerError",
    "IssuePipeChecker",
    "OfferedUop",
    "check_identity",
    "check_response_exclusive",
]
