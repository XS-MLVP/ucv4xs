"""Independent checker skeleton for the IssueQueueFaluFmul environment.

Expected values are always supplied by the caller from the accepted spec or an
independent input/response history model.  The checker never reads the actual
DUT to construct an expectation and never relaxes a comparison.
"""

from dataclasses import dataclass
from typing import Any, Mapping


class CheckMismatch(AssertionError):
    """Raised when an independent expectation disagrees with the observation."""


@dataclass(frozen=True)
class StatusExpectation:
    """Independent expectation for the three status outputs on one edge."""

    valid_num: int
    can_accept: int
    busytable_valid: int
    busytable_bits: int | None = None


class IssueQueueFaluFmulChecker:
    """Compare status/deq observations against caller-supplied expectations."""

    def __init__(self) -> None:
        self.checks = 0
        self.history: list[tuple[str, str, str]] = []

    def compare_status(
        self,
        actual: Mapping[str, Any],
        expected: StatusExpectation,
        *,
        context: str = "",
    ) -> bool:
        pairs = [
            ("validNum", expected.valid_num),
            ("canAccept", expected.can_accept),
            ("busytableValid", expected.busytable_valid),
        ]
        if expected.busytable_bits is not None:
            pairs.append(("busytableBits", expected.busytable_bits))

        differences = []
        for key, want in pairs:
            if key not in actual:
                differences.append(f"{key}: missing from observation")
                continue
            got = int(actual[key])
            if got != int(want):
                differences.append(f"{key}: expected={int(want)} actual={got}")

        self.checks += 1
        if differences:
            message = "; ".join(differences)
            self.history.append((context, "FAIL", message))
            raise CheckMismatch(f"{context}: {message}" if context else message)
        self.history.append((context, "PASS", ""))
        return True

    def check_status(
        self,
        snapshot,
        expected: StatusExpectation,
        *,
        context: str = "",
    ) -> bool:
        outputs = snapshot.outputs_plain()
        actual = {
            "validNum": outputs["validNum"],
            "canAccept": outputs["canAccept"],
            "busytableValid": outputs["busyTable"]["valid"],
            "busytableBits": outputs["busyTable"]["bits"],
        }
        return self.compare_status(actual, expected, context=context)

    def compare_deq(
        self,
        actual: Mapping[str, Any],
        expected_valid: int,
        expected_identity: Mapping[str, Any] | None = None,
        *,
        context: str = "",
    ) -> bool:
        differences = []
        if int(actual["valid"]) != int(expected_valid):
            differences.append(
                f"deq.valid: expected={int(expected_valid)} actual={int(actual['valid'])}"
            )
        if expected_valid and expected_identity:
            for key, want in expected_identity.items():
                if key not in actual:
                    differences.append(f"deq.{key}: missing from observation")
                    continue
                got = int(actual[key])
                if got != int(want):
                    differences.append(
                        f"deq.{key}: expected={int(want)} actual={got}"
                    )

        self.checks += 1
        if differences:
            message = "; ".join(differences)
            self.history.append((context, "FAIL", message))
            raise CheckMismatch(f"{context}: {message}" if context else message)
        self.history.append((context, "PASS", ""))
        return True

    def check_deq(
        self,
        snapshot,
        expected_valid: int,
        expected_identity: Mapping[str, Any] | None = None,
        *,
        context: str = "",
    ) -> bool:
        outputs = snapshot.outputs_plain()
        return self.compare_deq(
            outputs["deq"],
            expected_valid,
            expected_identity,
            context=context,
        )
