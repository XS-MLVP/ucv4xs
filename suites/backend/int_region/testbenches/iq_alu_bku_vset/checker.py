"""Field-level comparisons tied to verification matrix identifiers."""

from __future__ import annotations

from suites.backend.int_region.testbenches.iq_alu_bku_vset.model import (
    actual_deq_projection,
    actual_og1_projection,
    expected_deq_projection,
    expected_og1_projection,
)
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import CycleObservation, IssueUop


def check_deq_payload(ut_check, uop: IssueUop, observation: CycleObservation) -> None:
    ut_check(
        "M-PAYLOAD-DEQ",
        expected=expected_deq_projection(uop),
        actual=actual_deq_projection(observation),
    )


def check_og1_payload(ut_check, uop: IssueUop, observation: CycleObservation) -> None:
    ut_check(
        "M-PAYLOAD-OG1",
        expected=expected_og1_projection(uop),
        actual=actual_og1_projection(observation),
    )


def check_vset_fields(
    ut_check,
    uop: IssueUop,
    observation: CycleObservation,
    *,
    matrix_id: str = "M-VSET-ORDINARY",
) -> None:
    expected = {
        **expected_deq_projection(uop),
        **{f"og1_{key}": value for key, value in expected_og1_projection(uop).items()},
    }
    actual = {
        **actual_deq_projection(observation),
        **{f"og1_{key}": value for key, value in actual_og1_projection(observation).items()},
    }
    ut_check(matrix_id, expected=expected, actual=actual)


def check_identity_sequence(
    ut_check,
    matrix_id: str,
    expected_identities: list[tuple[int, int, int, int]],
    observations: list[CycleObservation],
) -> None:
    actual_identities = [obs.identity for obs in observations]
    ut_check(matrix_id, expected=expected_identities, actual=actual_identities)


def check_no_activity(
    ut_check,
    matrix_id: str,
    observations: list[CycleObservation],
) -> None:
    ut_check(
        matrix_id,
        expected={
            "deq_valid": [0 for _ in observations],
            "wakeup_valid": [0 for _ in observations],
        },
        actual={
            "deq_valid": [obs.deq_valid for obs in observations],
            "wakeup_valid": [obs.wakeup_valid for obs in observations],
        },
    )
