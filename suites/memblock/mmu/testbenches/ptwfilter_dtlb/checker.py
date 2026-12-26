"""Independent comparison helpers for PTWFilter_1 environment checks.

Expected values are computed by the caller from the specification and the
input history; this module only compares immutable snapshots against those
values through the Toffee ``ut_check``/Scoreboard path. It never reads DUT
internals and never derives expected values from actual DUT output.
"""

from typing import Any, Dict, Optional, Tuple

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    CycleSnapshot,
    ExpectedResponse,
    FILL_DATA_FIELD_WIDTHS,
    Reply,
    Response,
)

SELFTEST_MATRIX = "M-ENV-LEGAL"


class PTWFilterChecker:
    """Compare DUT observations with independently derived expected values."""

    def __init__(self, ut_check) -> None:
        self._ut_check = ut_check

    def check(self, matrix_id: str, expected: Any, actual: Any) -> None:
        self._ut_check(matrix_id, expected=expected, actual=actual)

    def check_response(
        self,
        matrix_id: str,
        expected: ExpectedResponse,
        response: Response,
    ) -> None:
        """Compare an expectation at specification precision with sampled width."""
        if not isinstance(expected, ExpectedResponse):
            raise TypeError("expected must be an ExpectedResponse")
        if not isinstance(response, Response):
            raise TypeError("response must be a Response")
        if expected.channel != response.channel:
            raise ValueError(
                f"channel mismatch: expected {expected.channel!r}, got {response.channel!r}"
            )
        fields = expected.compared_fields
        expected_values = {
            name: (expected.values[name], expected.spec_widths[name]) for name in fields
        }
        actual_values = {
            name: (response.values[name], response.widths[name]) for name in fields
        }
        self.check(matrix_id, expected_values, actual_values)

    def check_walk(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        valid: int,
        vpn: Optional[int] = None,
        mode: Optional[int] = None,
    ) -> None:
        """Compare walk valid and, only when valid, the key/mode payload."""
        actual = (
            snapshot.walk.valid,
            snapshot.walk.vpn if snapshot.walk.valid else None,
            snapshot.walk.s2xlate if snapshot.walk.valid else None,
        )
        expected = (
            valid,
            vpn if valid else None,
            mode if valid else None,
        )
        self.check(matrix_id, expected, actual)

    def check_fill_vector(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        valid: int,
        vector_a: int,
        vector_b: int,
        vector_c: int,
    ) -> None:
        """Compare r+1 fill valid and the three group vectors together."""
        actual = (
            snapshot.fill.valid,
            snapshot.fill.vector_a,
            snapshot.fill.vector_b,
            snapshot.fill.vector_c,
        )
        expected = (valid, vector_a, vector_b, vector_c)
        self.check(matrix_id, expected, actual)

    def check_fill_payload(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        expected_reply: Reply,
        *,
        expected_from_hw_prefetch: int,
    ) -> None:
        """Compare pass-through payload only on a valid fill observation."""
        names = list(FILL_DATA_FIELD_WIDTHS)
        actual = tuple(snapshot.fill.data[name] for name in names)
        expected_values = dict(expected_reply.to_drive_dict())
        expected_values.pop("valid", None)
        expected_values["fromHwPrefetch"] = expected_from_hw_prefetch
        expected = tuple(expected_values[name] for name in names)
        self.check(matrix_id, expected, actual)

    def check_fill_attrs(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        expected_get_gpa: Dict[str, Optional[int]],
        expected_prefetch: Optional[int],
    ) -> None:
        """Compare group-level attributes; unmatched groups are ignored."""
        actual = {
            "gpa_a": snapshot.fill.get_gpa_a if snapshot.fill.vector_a else None,
            "gpa_b": snapshot.fill.get_gpa_b if snapshot.fill.vector_b else None,
            "gpa_c": snapshot.fill.get_gpa_c if snapshot.fill.vector_c else None,
            "fromHwPrefetch": (
                snapshot.fill.data["fromHwPrefetch"] if snapshot.fill.valid else None
            ),
        }
        expected = {
            "gpa_a": expected_get_gpa.get("a") if snapshot.fill.vector_a else None,
            "gpa_b": expected_get_gpa.get("b") if snapshot.fill.vector_b else None,
            "gpa_c": expected_get_gpa.get("c") if snapshot.fill.vector_c else None,
            "fromHwPrefetch": expected_prefetch if snapshot.fill.valid else None,
        }
        self.check(matrix_id, expected, actual)

    def check_hint_req(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        lane: int,
        *,
        expected_id: int,
        expected_full: int,
    ) -> None:
        if lane not in (0, 1, 2):
            raise ValueError("request hint exists only for A lanes 0, 1 and 2")
        actual = (snapshot.hint.req_id[lane], snapshot.hint.req_full[lane])
        self.check(matrix_id, (expected_id, expected_full), actual)

    def check_hint_resp(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        valid: int,
        hint_id: Optional[int] = None,
        replay_all: Optional[int] = None,
    ) -> None:
        actual = (
            snapshot.hint.resp_valid,
            snapshot.hint.resp_id if snapshot.hint.resp_valid else None,
            snapshot.hint.resp_replay_all if snapshot.hint.resp_valid else None,
        )
        expected = (
            valid,
            hint_id if valid else None,
            replay_all if valid else None,
        )
        self.check(matrix_id, expected, actual)

    def check_fast_hint(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        valid: int,
        fast_id: Optional[int] = None,
    ) -> None:
        actual = (
            snapshot.hint.fast_valid,
            snapshot.hint.fast_id if snapshot.hint.fast_valid else None,
        )
        expected = (valid, fast_id if valid else None)
        self.check(matrix_id, expected, actual)

    def check_quiet(
        self,
        matrix_id: str,
        snapshot: CycleSnapshot,
        *,
        fill_valid: int = 0,
        walk_valid: int = 0,
        hint_resp_valid: int = 0,
        fast_hint_valid: int = 0,
    ) -> None:
        """Compare valid/indicator bits only; data without valid is not compared."""
        actual = (
            snapshot.fill.valid,
            snapshot.walk.valid,
            snapshot.hint.resp_valid,
            snapshot.hint.fast_valid,
        )
        expected = (fill_valid, walk_valid, hint_resp_valid, fast_hint_valid)
        self.check(matrix_id, expected, actual)
