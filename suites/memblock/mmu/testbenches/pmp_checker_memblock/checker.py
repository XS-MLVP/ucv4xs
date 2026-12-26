"""Response checker for PMPChecker_9.

Compares the four-bit response captured from the real DUT against the
independent expected value produced by ``model.PMPReferenceModel`` and ties
the comparison to the verification matrix identifier through ``ut_check``.
"""

from __future__ import annotations

from toffee import Scoreboard, ScoreboardMismatch

OUTPUT_KEYS = ("io_resp_ld", "io_resp_st", "io_resp_instr", "io_resp_mmio")


class PMPCheckerChecker:
    """Single comparison entry for full four-bit response snapshots."""

    def __init__(self, ut_check=None) -> None:
        self._ut_check = ut_check

    def compare(
        self,
        matrix_id: str,
        *,
        expected: dict[str, int],
        actual: dict[str, int],
    ) -> None:
        missing_expected = [k for k in OUTPUT_KEYS if k not in expected]
        missing_actual = [k for k in OUTPUT_KEYS if k not in actual]
        if missing_expected or missing_actual:
            raise AssertionError(
                f"incomplete response fields: expected missing {missing_expected}, "
                f"actual missing {missing_actual}"
            )
        extra_expected = [k for k in expected if k not in OUTPUT_KEYS]
        extra_actual = [k for k in actual if k not in OUTPUT_KEYS]
        if extra_expected or extra_actual:
            raise AssertionError(
                f"unexpected response fields: expected extra {extra_expected}, "
                f"actual extra {extra_actual}"
            )
        for name, mapping in (("expected", expected), ("actual", actual)):
            for key in OUTPUT_KEYS:
                value = mapping[key]
                if type(value) is not int or value not in (0, 1):
                    raise AssertionError(
                        f"invalid {name} value for {key}: {value!r} does not fit "
                        "the 1-bit specification precision"
                    )
        if self._ut_check is not None:
            self._ut_check(matrix_id, expected=expected, actual=actual)
        else:
            Scoreboard(matrix_id).check(expected=expected, actual=actual)


__all__ = ["OUTPUT_KEYS", "PMPCheckerChecker", "ScoreboardMismatch"]
