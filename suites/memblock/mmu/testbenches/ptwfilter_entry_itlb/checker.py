"""Comparison helpers that bind PTWFilterEntry observations to matrix cells."""

from __future__ import annotations

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import CycleExpectation, CycleObservation


def check_cycle(ut_check, expected: CycleExpectation, observation: CycleObservation) -> None:
    """Compare the full pre-edge output snapshot against one expectation."""
    ut_check(
        "M-SEND-VALID-EQUIV",
        expected=expected.walk_valid,
        actual=observation.walk.valid,
    )
    if expected.walk_valid:
        expected_payload = (expected.walk_vpn, expected.walk_mode)
        actual_payload = (observation.walk.vpn, observation.walk.s2xlate)
        if expected.handshake:
            ut_check("M-SEND-LOWEST", expected=expected_payload, actual=actual_payload)
        else:
            ut_check(
                "M-WAIT-HOLD-PAYLOAD",
                expected=expected_payload,
                actual=actual_payload,
            )

    if expected.resp_valid:
        if expected.hit_count == "zero":
            ut_check(
                "M-HIT-ZERO-REFILL",
                expected=0,
                actual=observation.notice.refill,
            )
            if expected.get_gpa is not None:
                ut_check(
                    "M-HIT-ZERO-GETGPA-KNOWN",
                    expected=expected.get_gpa,
                    actual=observation.notice.get_gpa,
                )
        elif expected.hit_count == "single":
            ut_check(
                "M-HIT-REFILL-SINGLE",
                expected=(1, expected.get_gpa),
                actual=(observation.notice.refill, observation.notice.get_gpa),
            )
        else:
            ut_check(
                "M-HIT-REFILL-MULTI",
                expected=(1, expected.get_gpa),
                actual=(observation.notice.refill, observation.notice.get_gpa),
            )
    else:
        ut_check(
            "M-HIT-INVALID-NOTICE",
            expected=(0, 0),
            actual=(observation.notice.refill, observation.notice.get_gpa),
        )


__all__ = ["check_cycle"]
