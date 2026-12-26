"""Independent comparison plumbing for DCacheEccCorrect outputs.

Expected values are supplied by the caller (eventually the independent
reference model/fixture); the checker never reads live DUT outputs to build an
expected value.  It uses Toffee's direct Scoreboard.check path because this
DUT has no asynchronous response stream requiring correlation.
"""

from __future__ import annotations

from toffee import Scoreboard

from .bundle import DATA_BITS, N_BANKS, N_WAYS, TAG_BITS


def _validate_expected(name: str, values, count: int, width: int) -> tuple[int, ...]:
    try:
        items = tuple(values)
    except TypeError as error:
        raise ValueError(f"{name} expected must be a sequence of integers") from error
    if len(items) != count:
        raise ValueError(f"{name} expected requires {count} values, got {len(items)}")
    limit = 1 << width
    result = []
    for index, value in enumerate(items):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} expected[{index}] must be an integer, got {value!r}")
        if value < 0 or value >= limit:
            raise ValueError(
                f"{name} expected[{index}]={value} does not fit in {width} bits"
            )
        result.append(value)
    return tuple(result)


class DCacheEccChecker:
    """Compare complete tag and data outputs via Toffee Scoreboard.check."""

    def __init__(self, name: str = "dcache_ecc_direct") -> None:
        self.name = name
        self._board = Scoreboard(name)

    @property
    def status(self):
        return self._board.status

    def check_tags(self, expected, actual) -> None:
        expected_t = _validate_expected("correctedTag", expected, N_WAYS, TAG_BITS)
        actual_t = tuple(actual)
        if len(actual_t) != N_WAYS:
            raise AssertionError(
                f"observed correctedTag has {len(actual_t)} ways, expected {N_WAYS}"
            )
        for way, (exp, act) in enumerate(zip(expected_t, actual_t)):
            self._board.check(expected=exp, actual=int(act))

    def check_data(self, expected, actual) -> None:
        expected_t = _validate_expected("correctedData", expected, N_BANKS, DATA_BITS)
        actual_t = tuple(actual)
        if len(actual_t) != N_BANKS:
            raise AssertionError(
                f"observed correctedData has {len(actual_t)} banks, expected {N_BANKS}"
            )
        for bank, (exp, act) in enumerate(zip(expected_t, actual_t)):
            self._board.check(expected=exp, actual=int(act))

    def check_snapshot(self, snapshot, *, expected_tags=None, expected_data=None) -> None:
        if expected_tags is not None:
            self.check_tags(expected_tags, snapshot.corrected_tags)
        if expected_data is not None:
            self.check_data(expected_data, snapshot.corrected_data)
