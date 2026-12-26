"""Environment-level comparison helpers for TLB_3.

These helpers connect transaction snapshots to Toffee's ``Scoreboard`` and the
host-supplied ``ut_check`` matrix comparison path.  They only check protocol
alignment/invariants; the independent translation/permission/walk/table oracle
lives in the reference model.
"""

from __future__ import annotations

from typing import Iterable, Mapping

from toffee import Scoreboard

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import LANES, Query


def result_port_names(lane: int) -> dict:
    """Map logical response fields to the physical output ports of one lane."""
    if lane not in LANES:
        raise ValueError(f"lane must be one of {LANES}, got {lane!r}")
    prefix = f"io_requestor_{lane}"
    return {
        "valid": f"{prefix}_resp_valid",
        "paddr": f"{prefix}_resp_bits_paddr_0",
        "pbmt": f"{prefix}_resp_bits_pbmt_0",
        "miss": f"{prefix}_resp_bits_miss",
        "gpf_ld": f"{prefix}_resp_bits_excp_0_gpf_ld",
        "pf_ld": f"{prefix}_resp_bits_excp_0_pf_ld",
        "af_ld": f"{prefix}_resp_bits_excp_0_af_ld",
        "protect_valid": f"io_pmp_{lane}_valid",
        "protect_paddr": f"io_pmp_{lane}_bits_addr",
        "protect_mode": f"io_pmpMode_{lane}",
        "walk_valid": f"io_ptw_req_{lane}_valid",
    }


def check_spec_widths(ut_check, tag: str, record, expected) -> None:
    """Compare sampled widths against specification precision for one lane."""
    ports = result_port_names(record.lane)
    expected_widths = {
        ports[field]: width for field, width in expected.spec_widths.items()
    }
    actual_widths = {
        port: record.sampled_width(port) for port in expected_widths
    }
    ut_check(tag, expected=expected_widths, actual=actual_widths)


def compare_value(tag: str, expected, actual) -> None:
    """Compare one expected/actual pair through Toffee's Scoreboard."""
    Scoreboard(tag).check(expected=expected, actual=actual)


def check_valid_vector(ut_check, tag: str, expected_lanes: Iterable[int], snapshot) -> None:
    """Compare the response valid vector against the accepted query lanes."""
    expected = {lane: (1 if lane in set(expected_lanes) else 0) for lane in LANES}
    actual = {lane: snapshot.result(lane).valid for lane in LANES}
    ut_check(tag, expected=expected, actual=actual)


def check_protect_alignment(snapshot) -> None:
    """Every valid response must carry an aligned protect valid and address."""
    for lane in LANES:
        result = snapshot.result(lane)
        protect = snapshot.protect(lane)
        compare_value(
            "ENV-PROTECT-VALID",
            expected=result.valid,
            actual=protect.valid,
        )
        if result.valid:
            compare_value(
                "ENV-PROTECT-ADDR",
                expected=result.paddr,
                actual=protect.addr,
            )


def check_query_acceptance(snapshot, queries: Iterable[Query]) -> None:
    """Response valid must equal the query valid vector of the accepting edge."""
    by_lane = {query.lane: query for query in queries}
    for lane in LANES:
        expected = 1 if lane in by_lane else 0
        compare_value(
            f"ENV-LANE-{lane}-VALID",
            expected=expected,
            actual=snapshot.result(lane).valid,
        )
