"""Independent checker and oracle for the MemTrigger combinational DUT.

Expected triggerAction is computed only from the observed input snapshot and
the formulas in ut_project/docs/spec/design/MemTrigger.md and
ut_project/docs/spec/verification/MemTrigger.md.  It never reads the DUT actual
output to construct an expectation.  The action=4'h0 breakpoint branch with
triggerCanRaiseBpExp=1 stays open (documentation 4'h0 vs RTL 4'hA): the checker
reports it as an open outcome and does not count it as a checked/passed
comparison.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

__all__ = [
    "ExpectedOutcome",
    "CheckResult",
    "MemTriggerChecker",
    "expected_trigger_action",
]

VADDR_LOW_MASK = (1 << 50) - 1


@dataclass(frozen=True)
class ExpectedOutcome:
    value: int | None
    basis: str
    reason: str
    raw_hits: tuple[bool, ...]
    can_fire: tuple[bool, ...]


@dataclass(frozen=True)
class CheckResult:
    snapshot: Any
    expected: int | None
    actual: int
    basis: str
    checked: bool
    passed: bool
    open: bool
    reason: str


def _raw_hit(slot: Any, snapshot: Any) -> bool:
    if slot.select or snapshot.debug_mode:
        return False
    if not slot.enable or not slot.load:
        return False
    if snapshot.is_vector_unit_stride:
        # Vector unit-stride path ignores isPrf; vaddr[49:4] is zero-extended
        # to 60 bits and compared with tdata2[63:4].  Equality of shifted
        # integers is equivalent to that zero-extension comparison.
        if (slot.tdata2 >> 4) != (snapshot.vaddr >> 4):
            return False
        select_bit = slot.tdata2 & 0xF
        return bool((snapshot.mask >> select_bit) & 1)
    if snapshot.is_prf:
        return False
    tdata2_low = slot.tdata2 & VADDR_LOW_MASK
    if slot.match_type == 0:
        return snapshot.vaddr == tdata2_low
    if slot.match_type == 2:
        return snapshot.vaddr >= tdata2_low
    if slot.match_type == 3:
        return snapshot.vaddr < tdata2_low
    # match_type == 1 (NAPOT) does not match on the scalar path.
    return False


def _can_fire(raw_hits: tuple[bool, ...], slots: tuple[Any, ...]) -> tuple[bool, ...]:
    result = [False, False, False, False]
    result[0] = bool(raw_hits[0] and not slots[0].chain)
    for index in range(1, 4):
        if not raw_hits[index] or slots[index].chain:
            result[index] = False
            continue
        previous = slots[index - 1]
        if previous.chain:
            result[index] = bool(raw_hits[index - 1]) and (
                previous.timing == slots[index].timing
            )
        else:
            result[index] = True
    return tuple(result)


def expected_trigger_action(snapshot: Any) -> ExpectedOutcome:
    """Compute the independent expected triggerAction from input fields only."""

    slots = tuple(snapshot.slots)
    if len(slots) != 4:
        raise ValueError(f"MemTrigger snapshot must contain 4 slots, got {len(slots)}")
    raw_hits = tuple(_raw_hit(slot, snapshot) for slot in slots)
    can_fire = _can_fire(raw_hits, slots)
    dmode = any(
        can_fire[index] and slots[index].action == 0x1 for index in range(4)
    )
    bp_candidate = any(
        can_fire[index] and slots[index].action == 0x0 for index in range(4)
    )
    if dmode:
        return ExpectedOutcome(
            0x1,
            "inferred",
            "any can_fire slot has action==4'h1 (DebugMode priority)",
            raw_hits,
            can_fire,
        )
    if bp_candidate and snapshot.trigger_can_raise_bp_exp:
        return ExpectedOutcome(
            None,
            "open",
            "breakpoint action=4'h0 with triggerCanRaiseBpExp=1: "
            "documentation 4'h0 vs RTL 4'hA conflict unresolved",
            raw_hits,
            can_fire,
        )
    return ExpectedOutcome(
        0xF,
        "inferred",
        "no DebugMode action and no enabled breakpoint action",
        raw_hits,
        can_fire,
    )


class MemTriggerChecker:
    """Direct comparison through Toffee Scoreboard for the single output port."""

    def __init__(self, name: str = "memtrigger.trigger_action"):
        self.name = name
        self.scoreboard = Scoreboard(name, compare=self._compare)
        self._open = 0
        self._open_results: list[CheckResult] = []

    @staticmethod
    def _compare(expected: Any, actual: Any) -> None:
        if int(expected) != int(actual):
            raise AssertionError(
                "triggerAction mismatch: "
                f"expected=0x{int(expected):X}, actual=0x{int(actual):X}"
            )

    def check(self, snapshot: Any) -> CheckResult:
        outcome = expected_trigger_action(snapshot)
        actual = int(snapshot.trigger_action)
        if outcome.value is None:
            self._open += 1
            result = CheckResult(
                snapshot=snapshot,
                expected=None,
                actual=actual,
                basis=outcome.basis,
                checked=False,
                passed=False,
                open=True,
                reason=outcome.reason,
            )
            self._open_results.append(result)
            return result
        self.scoreboard.check(expected=outcome.value, actual=actual)
        return CheckResult(
            snapshot=snapshot,
            expected=outcome.value,
            actual=actual,
            basis=outcome.basis,
            checked=True,
            passed=True,
            open=False,
            reason=outcome.reason,
        )

    @property
    def open_count(self) -> int:
        return self._open

    @property
    def open_results(self) -> tuple[CheckResult, ...]:
        return tuple(self._open_results)

    @property
    def checked_count(self) -> int:
        return self.scoreboard.status.checked

    @property
    def passed_count(self) -> int:
        return self.scoreboard.status.passed

    @property
    def failed_count(self) -> int:
        return self.scoreboard.status.failed

    def status(self) -> dict[str, Any]:
        status = self.scoreboard.status
        return {
            "name": self.name,
            "checked": status.checked,
            "passed": status.passed,
            "failed": status.failed,
            "open": self._open,
        }
