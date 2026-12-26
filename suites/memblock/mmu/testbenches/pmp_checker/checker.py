"""Independent checker wiring model expectations to Toffee comparisons."""

from __future__ import annotations

from collections.abc import Mapping

from suites.memblock.mmu.testbenches.pmp_checker.model import RESPONSE_FIELDS, expected_response


def response_tuple(value):
    """Convert a Response object or response mapping to a five-bit tuple."""
    if isinstance(value, Mapping):
        return tuple(int(value[name]) for name in RESPONSE_FIELDS)
    return tuple(int(getattr(value, name)) for name in RESPONSE_FIELDS)


def expected_tuple(mode, debug, pmp, pma, addr, cmd):
    """Return the independent expected response as a five-bit tuple."""
    return response_tuple(
        expected_response(mode, debug, pmp, pma, addr, cmd)
    )


def check_response(
    ut_check, matrix_id, *, mode, debug, pmp, pma, addr, cmd, actual
):
    """Compare one stable input group's observed response with the model."""
    expected = expected_response(mode, debug, pmp, pma, addr, cmd)
    ut_check(
        matrix_id,
        expected=response_tuple(expected),
        actual=response_tuple(actual),
    )
    return expected
