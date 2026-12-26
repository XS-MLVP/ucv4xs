"""Comparison helpers and minimal fixed oracle for HPTW responses.

Expected payloads come from independent specification rules or hand-derived
specification samples; actual payloads come from the environment's sampled
DUT response snapshot.  Comparison uses Toffee's Scoreboard so mismatches are
reported consistently.  Response width reports are compared separately from
functional values so sampled width never replaces specification precision.
"""

from __future__ import annotations

from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.mmu.testbenches.hptw.transactions import (
    RESPONSE_FIELDS,
    RESPONSE_SPEC_WIDTHS,
    HptwConfig,
    HptwRequest,
)


MINIMAL_LEGAL_CFG = HptwConfig(
    hgatp_mode=9,
    hgatp_vmid=0x1234,
    hgatp_ppn=0x10,
    mbmc_BME=0,
    mbmc_CMODE=0,
    mPBMTE=0,
)

MINIMAL_LEGAL_REQUEST = HptwRequest(
    source=1,
    id=5,
    gvpn=0x123456789A,
    ppn=0xABCDE,
    l1Hit=1,
)

MINIMAL_LEGAL_LEAF_PTE = (0x1234 << 10) | 0xD3

MINIMAL_LEGAL_READ_ADDR = (MINIMAL_LEGAL_REQUEST.ppn << 12) | (
    (MINIMAL_LEGAL_REQUEST.gvpn & 0x1FF) << 3
)

MINIMAL_LEGAL_EXPECTED_RESPONSE = {
    "tag": 0x123456789A,
    "vmid": 0x1234,
    "n": 0,
    "pbmt": 0,
    "ppn": 0x1234,
    "perm_d": 1,
    "perm_a": 1,
    "perm_x": 0,
    "perm_w": 0,
    "perm_r": 1,
    "level": 0,
    "gpf": 0,
    "gaf": 0,
    "id": 5,
}


def minimal_legal_expected_response() -> dict:
    """Return a fresh copy of the hand-derived minimal legal response."""
    return dict(MINIMAL_LEGAL_EXPECTED_RESPONSE)


def compare_payload(ut_check, matrix_id, expected, actual):
    """Compare two complete payload mappings through the framework checker."""
    if ut_check is not None:
        ut_check(matrix_id, expected=expected, actual=actual)
    else:
        Scoreboard(matrix_id).check(expected=expected, actual=actual)


def response_projection(payload: dict, fields=RESPONSE_FIELDS) -> dict:
    """Select the specified response fields, rejecting missing keys."""
    projection = {}
    for name in fields:
        if name not in payload:
            raise KeyError(f"response payload is missing field {name!r}")
        projection[name] = payload[name]
    return projection


def check_response(ut_check, matrix_id, expected: dict, actual: dict, fields=RESPONSE_FIELDS):
    """Compare the required response fields, never filling missing bits."""
    expected_projection = response_projection(expected, fields)
    actual_projection = response_projection(actual, fields)
    compare_payload(ut_check, matrix_id, expected_projection, actual_projection)


def check_response_widths(
    ut_check,
    matrix_id,
    sampled_widths: dict,
    spec_widths: dict = RESPONSE_SPEC_WIDTHS,
):
    """Compare sampled readable widths with the independent specification widths."""
    expected = dict(spec_widths)
    actual = response_projection(sampled_widths, tuple(expected))
    compare_payload(ut_check, matrix_id, expected, actual)


def check_widths(ut_check, matrix_id, width_report: dict):
    """Compare actual readable widths with the specification widths."""
    expected = width_report["spec_widths"]
    actual = width_report["actual_widths"]
    compare_payload(ut_check, matrix_id, expected, actual)


__all__ = [
    "MINIMAL_LEGAL_CFG",
    "MINIMAL_LEGAL_EXPECTED_RESPONSE",
    "MINIMAL_LEGAL_LEAF_PTE",
    "MINIMAL_LEGAL_READ_ADDR",
    "MINIMAL_LEGAL_REQUEST",
    "RESPONSE_SPEC_WIDTHS",
    "ScoreboardMismatch",
    "check_response",
    "check_response_widths",
    "check_widths",
    "compare_payload",
    "minimal_legal_expected_response",
    "response_projection",
]
