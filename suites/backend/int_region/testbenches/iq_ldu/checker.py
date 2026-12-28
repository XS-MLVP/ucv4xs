"""Comparison helpers that connect independent expectations to ut_check."""

from suites.backend.int_region.testbenches.iq_ldu.transactions import OutputSnapshot, Uop


def _actual(snapshot: OutputSnapshot, names: list[str]) -> dict[str, int]:
    return {name: snapshot.get(name) for name in names}


def compare_deq_fields(
    ut_check,
    matrix_id: str,
    expected: dict[str, int],
    snapshot: OutputSnapshot,
) -> None:
    actual = _actual(snapshot, list(expected))
    ut_check(matrix_id, expected=expected, actual=actual)


def compare_deq_identity(
    ut_check,
    matrix_id: str,
    uop: Uop,
    snapshot: OutputSnapshot,
) -> None:
    expected = {"deq_robIdx_value": uop.uid & 0xFF}
    actual = _actual(snapshot, ["deq_robIdx_value"])
    ut_check(matrix_id, expected=expected, actual=actual)


def compare_wakeup(
    ut_check,
    matrix_id: str,
    expected: dict[str, int],
    snapshot: OutputSnapshot,
) -> None:
    actual = _actual(snapshot, list(expected))
    ut_check(matrix_id, expected=expected, actual=actual)


def compare_count(
    ut_check,
    matrix_id: str,
    expected: int,
    snapshot: OutputSnapshot,
) -> None:
    ut_check(matrix_id, expected=expected, actual=snapshot.valid_count)
