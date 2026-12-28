"""Independent comparison helpers for IssueQueueStdMoud_1 observations."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol

from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import MicroOp


class ObservationLike(Protocol):
    payload: Mapping[str, int]
    op: MicroOp | None


def compare_fields(
    ut_check: Any,
    cell_id: str,
    expected: Mapping[str, int],
    actual: Mapping[str, int],
) -> None:
    """Compare every expected field and never derive expected from actual."""
    missing = sorted(set(expected) - set(actual))
    if missing:
        raise KeyError(f"{cell_id}: actual snapshot missing fields {missing}")
    exp = {name: int(expected[name]) for name in expected}
    act = {name: int(actual[name]) for name in expected}
    ut_check(cell_id, expected=exp, actual=act)


def check_issue_payload(
    ut_check: Any,
    op: MicroOp,
    observation: ObservationLike,
) -> None:
    """Compare the public deq payload and aligned og1 payload."""
    compare_fields(
        ut_check,
        "M-PAYLOAD-DEQ",
        op.expected_deq_payload(),
        observation.payload,
    )
    compare_fields(
        ut_check,
        "M-PAYLOAD-OG1",
        op.expected_og1_payload(),
        observation.payload,
    )


def check_lrq_wakeup(
    ut_check: Any,
    op: MicroOp,
    observation: ObservationLike,
) -> None:
    """Compare LRQ wakeup valid and sqIdx fields at the issue edge."""
    compare_fields(
        ut_check,
        "M-LRQ-VALID",
        {"io_wakeupToLRQ_0_valid": 1},
        observation.payload,
    )
    compare_fields(
        ut_check,
        "M-LRQ-FIELDS",
        {
            "io_wakeupToLRQ_0_bits_sqIdx_first_flag": op.sq_idx_first,
            "io_wakeupToLRQ_0_bits_sqIdx_second_flag": op.sq_idx_second,
            "io_wakeupToLRQ_0_bits_sqIdx_value": op.sq_idx,
        },
        observation.payload,
    )


def issue_identities(
    observations: Iterable[ObservationLike],
) -> list[tuple[int, int, int]]:
    return [
        (
            item.payload["io_deqDelay_0_bits_robIdx_flag"],
            item.payload["io_deqDelay_0_bits_robIdx_value"],
            item.payload["io_deqDelay_0_bits_robIdx_isFormer"],
        )
        for item in observations
    ]


def check_issue_sequence(
    ut_check: Any,
    cell_id: str,
    expected_ops: Sequence[MicroOp],
    observations: Sequence[ObservationLike],
) -> None:
    """Compare identity order and completion count for a bounded window."""
    expected = [op.identity for op in expected_ops]
    actual = issue_identities(observations)
    ut_check(cell_id, expected=expected, actual=actual)


def check_no_issue(
    ut_check: Any,
    cell_id: str,
    observations: Sequence[ObservationLike],
) -> None:
    """Require an empty issue list in a bounded observation window."""
    ut_check(cell_id, expected=[], actual=issue_identities(observations))
