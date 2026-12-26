"""Independent comparison helpers for FltRegionModule observations.

The expected values are always produced by the independent specification
model or by explicit input history; nothing here reads DUT state to form an
expectation. All comparisons go through the pytest ut_check matrix ids.
"""
from __future__ import annotations

import copy


WB_KINDS = ("fpWbNext", "gpWbNext")


def wb_record(ev):
    return {
        "kind": ev.kind,
        "pipe": ev.pipe,
        "pdest": ev.pdest,
        "data": ev.data,
        "fflags": ev.fflags,
        "rob_value": ev.rob_value,
        "rob_flag": ev.rob_flag,
        "rob_is_former": ev.rob_is_former,
    }


def expected_wb(*, kind="fpWbNext", pipe=0, pdest=0, data=0, fflags=0,
                rob_value=0, rob_flag=0, rob_is_former=0):
    return {
        "kind": kind,
        "pipe": pipe,
        "pdest": pdest,
        "data": data,
        "fflags": fflags,
        "rob_value": rob_value,
        "rob_flag": rob_flag,
        "rob_is_former": rob_is_former,
    }


def _sort_key(row):
    return (
        row.get("kind", ""),
        row.get("pipe", 0),
        row.get("rob_flag", 0),
        row.get("rob_value", 0),
        row.get("rob_is_former", 0),
        row.get("pdest", 0),
        row.get("data", 0),
        row.get("fflags", 0),
    )


def normalize_writebacks(events, kinds=WB_KINDS):
    rows = [wb_record(ev) for ev in events if ev.kind in kinds]
    rows.sort(key=_sort_key)
    return rows


def normalize_expected(records):
    rows = [copy.deepcopy(r) for r in records]
    rows.sort(key=_sort_key)
    return rows


def check_writebacks(ut_check, matrix_id, expected, actual_events, *, kinds=WB_KINDS):
    """Compare the complete writeback multiset by identity and value."""
    exp = normalize_expected(expected)
    act = normalize_writebacks(actual_events, kinds)
    ut_check(matrix_id, expected=exp, actual=act)
    return act


def check_expected_records(ut_check, matrix_id, expected, actual):
    exp = normalize_expected(expected)
    act = normalize_expected(actual)
    ut_check(matrix_id, expected=exp, actual=act)
    return act


def flip_data_bit(records, *, index=0, bit=0):
    mutated = copy.deepcopy(records)
    mutated[index]["data"] ^= (1 << bit)
    return mutated


def change_pdest(records, *, index=0, pdest=1):
    mutated = copy.deepcopy(records)
    mutated[index]["pdest"] = pdest
    return mutated
