"""Comparison helpers for ExceptionInfoGen.

Uses Toffee's Scoreboard/ut_check for recursive field comparison and matrix-id
association.  Expected values are always produced by the independent model,
never from actual DUT outputs.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from toffee import Scoreboard

from .transactions import ExpectedOutput, OutputSnapshot


class ExceptionInfoGenChecker:
    """Compare exported output fields independently from the model."""

    def __init__(self, ut_check=None):
        self.ut_check = ut_check
        self.scoreboard = Scoreboard("ExceptionInfoGen")

    @staticmethod
    def _expected_dict(expected: ExpectedOutput) -> dict[str, int]:
        return {
            "vaddr": int(expected.vaddr),
            "gpaddr": int(expected.gpaddr),
            "isForVSnonLeafPTE": int(expected.isForVSnonLeafPTE),
        }

    @staticmethod
    def _actual_dict(actual: OutputSnapshot) -> dict[str, int]:
        return {
            "vaddr": int(actual.vaddr),
            "gpaddr": int(actual.gpaddr),
            "isForVSnonLeafPTE": int(actual.isForVSnonLeafPTE),
        }

    def check_output(
        self,
        expected: ExpectedOutput,
        actual: OutputSnapshot,
        *,
        matrix_id: Optional[str] = None,
        context: Optional[Any] = None,
    ) -> None:
        exp = self._expected_dict(expected)
        act = self._actual_dict(actual)
        if matrix_id is not None and self.ut_check is not None:
            self.ut_check(matrix_id, expected=exp, actual=act)
        else:
            self.scoreboard.check(expected=exp, actual=act)

    def check_fields(
        self,
        expected: Mapping[str, Any],
        actual: Mapping[str, Any],
        *,
        matrix_id: Optional[str] = None,
        context: Optional[Any] = None,
    ) -> None:
        exp = dict(expected)
        act = dict(actual)
        if matrix_id is not None and self.ut_check is not None:
            self.ut_check(matrix_id, expected=exp, actual=act)
        else:
            self.scoreboard.check(expected=exp, actual=act)

    def check_widths(
        self,
        actual_widths: Mapping[str, int],
        spec_widths: Mapping[str, int],
        *,
        matrix_id: Optional[str] = None,
        context: Optional[Any] = None,
    ) -> None:
        self.check_fields(
            dict(spec_widths),
            dict(actual_widths),
            matrix_id=matrix_id,
            context=context,
        )


__all__ = ["ExceptionInfoGenChecker"]
