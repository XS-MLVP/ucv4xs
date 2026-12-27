"""Exercise Toffee bin accounting with isolated, synthetic observations."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import re
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.coverage import CHECKPOINT_GAPS, GROUPS, CDPCoverage, GOAL


pytestmark = pytest.mark.selftest


def _point_counts(coverage, group, point):
    report = coverage.groups[f"G-CDP-{group}"].report()
    return next(row["counts"] for row in report["points"] if row["name"] == point)


@pytest.fixture
def auxiliary():
    return CDPCoverage(capture=False, prefix="CDP-AUX")


def test_local_coverage_isolation(auxiliary):
    """Local counts stay independent of the public coverage instances."""
    official = CDPCoverage()

    auxiliary.detect_ingress_edge(lane=3, offered=True, enabled=True, eligible=True)

    assert _point_counts(auxiliary, "INGRESS", "lane") == {
        "lane_0": 0, "lane_1": 0, "lane_2": 0, "lane_3": 1,
    }
    assert all(
        count == 0
        for group in official.groups.values()
        for point in group.report()["points"]
        for count in point["counts"].values()
    )


def test_coverage_contract_references():
    docs = SUITE_ROOT / "docs" / "spec"
    design = (docs / "design" / "cdp_prefetcher.md").read_text(encoding="utf-8")
    verification = (docs / "verification" / "cdp_prefetcher.md").read_text(encoding="utf-8")
    groups = set(re.findall(r"^  - id: (G-CDP-[A-Z0-9-]+)$", design, re.M))
    checkpoints = set(re.findall(r"^  - id: (CP-CDP-[A-Z0-9-]+)$", design, re.M))
    scenarios = set(re.findall(r"^  - id: (SC-CDP-[A-Z0-9-]+)$", verification, re.M))

    assert {group.name for group in GROUPS} == groups
    implemented = set()
    for group in GROUPS:
        assert group.goal == GOAL == 100
        for point in group.points:
            assert point.goal == GOAL and point.weight > 0
            checkpoint, scenario_list = point.description.split(" | ")
            implemented.add(checkpoint)
            assert set(scenario_list.split(", ")) <= scenarios
    assert not implemented.intersection(CHECKPOINT_GAPS)
    assert implemented | CHECKPOINT_GAPS.keys() == checkpoints
    assert {record[0] for record in CHECKPOINT_GAPS.values()} <= scenarios


def test_partial_write_and_acceptance_are_distinct(auxiliary):
    auxiliary.detect_ingress_edge(
        lane=0, offered=True, enabled=True, eligible=True,
        free_before=1, write_mask=1, committed=0, popped=False,
    )
    auxiliary.detect_ingress_edge(
        lane=0, offered=True, enabled=True, eligible=True,
        free_before=1, write_mask=1, committed=None, popped=False,
    )
    auxiliary.detect_ingress_edge(
        lane=0, offered=False, enabled=False, popped=True, popped_half=1, used_after=1,
    )
    assert _point_counts(auxiliary, "INGRESS", "detect_consumption")["drained_after_partial"] == 0
    auxiliary.detect_ingress_edge(
        lane=0, offered=False, enabled=False, popped=True, popped_half=0, used_after=0,
    )

    assert _point_counts(auxiliary, "INGRESS", "detect_capacity_outcome") == {
        "full_no_pop_no_write": 0, "full_pop_no_write": 0,
        "one_free_low_only": 1, "two_free_both_committed": 0,
    }
    assert _point_counts(auxiliary, "INGRESS", "detect_consumption") == {
        "low": 1, "high": 1, "old_entry_enable_low": 2, "drained_after_partial": 1,
    }


def _query(coverage, edge, **overrides):
    observation = {
        "valids": (True, False), "readies": (True, False),
        "shared_valid": True, "shared_ready": True, "group_index": 17,
        "response_valid": False, "consumption_mask": 0, "routed_owner": None,
        "train_write_valid": False, "sweep_active": False,
        "bank_readies": (True, True, True), "train_identity": 51,
    }
    coverage.filter_query_edge(edge=edge, **(observation | overrides))


def test_blocked_filter_query_does_not_own_previous_response(auxiliary):
    _query(auxiliary, 1)
    _query(
        auxiliary, 2, valids=(False, True), readies=(False, False), shared_ready=False,
        response_valid=True, routed_owner=0, consumption_mask=1, train_write_valid=True,
    )
    _query(
        auxiliary, 3, valids=(False, False), readies=(False, False), shared_valid=False,
        response_valid=True, routed_owner=1, consumption_mask=2,
    )

    assert _point_counts(auxiliary, "FILTER", "query_accept") == {
        "train": 1, "send": 0, "both_train_grant": 0, "both_send_grant": 0,
    }
    assert _point_counts(auxiliary, "FILTER", "query_consume") == {
        "train": 1, "send": 0, "train_then_send": 0, "send_then_train": 0,
    }
    assert _point_counts(
        auxiliary, "FILTER", "query_block_and_return"
    )["train_write_blocks_with_prior_consume"] == 1


def test_retry_accept_and_matching_translation_effect(auxiliary):
    request = dict(valid=True, stall_edges=1, reloaded=False, retry_armed=True, offer_identity=17)
    auxiliary.tlb_request_edge(ready=False, **request)
    auxiliary.tlb_request_edge(ready=True, **request)
    response = dict(
        accepted_attempt=(17, True), miss=False, flags=(False, False, False),
        pbmt=0, pmp=(False, False), prior_pmp=(True, False), translated=True,
        released=False, retry_enabled_after=False,
    )
    auxiliary.tlb_response_effect(response_valid=False, **response)
    assert not any(_point_counts(auxiliary, "TRANSLATE", "response_and_effect").values())
    auxiliary.tlb_response_effect(response_valid=True, **response)

    retry = _point_counts(auxiliary, "TRANSLATE", "retry_progress")
    assert retry["retry_stalled"] == retry["retry_accepted"] == retry["retry_translated"] == 1
    assert retry["retry_released_on_miss"] == 0
    assert _point_counts(auxiliary, "TRANSLATE", "response_and_effect")["clean_translated"] == 1
    assert _point_counts(auxiliary, "TRANSLATE", "pmp_phase_change")["prior_block_current_allow"] == 1


@pytest.mark.parametrize("held", [False, True])
def test_sweep_exit_requires_separate_write_and_read_events(auxiliary, held):
    _query(
        auxiliary, 63, readies=(False, False), shared_ready=False,
        sweep_active=True, bank_readies=(False, True, True),
    )
    auxiliary.sram_sweep_edge(
        active=True, active_after=False, row=63, ack=False, hold=held,
        array_write_mask=0 if held else 15, actual_addr=63, actual_data=0,
        train_query_valid=True, shared_ready=False, query_group=17, train_identity=51,
    )
    _query(auxiliary, 64)
    _query(
        auxiliary, 65, valids=(False, False), shared_valid=False,
        response_valid=True, routed_owner=0, consumption_mask=1,
    )
    assert _point_counts(auxiliary, "RESET", "sweep_control_row")["row_63"] == 1
    assert _point_counts(auxiliary, "RESET", "sweep_zero_write_row")["row_63"] == int(not held)
    assert _point_counts(auxiliary, "RESET", "sweep_exit") == {
        "last_write_and_exit": int(not held), "hold_skips_actual_write": int(held),
    }
    assert set(_point_counts(auxiliary, "RESET", "functional_recovery").values()) == {int(not held)}


def test_mbist_ack_without_readback_does_not_complete_read(auxiliary):
    auxiliary.sram_mbist_write_edge(
        bank=0, ack=True, write_enable=True, selected=True, hold=False,
        requested_mask=5, actual_mask=5, actual_addr=63, addr=0, addr_rd=63,
        sweeping=False,
    )
    auxiliary.sram_readback_settled(
        bank=0, read_edge=81, edge=81, address=63, mbist=True, data=0,
    )
    assert _point_counts(auxiliary, "SRAM", "mbist_write")["meta_alternating"] == 1
    assert not any(_point_counts(auxiliary, "SRAM", "mbist_readback_bank").values())
    auxiliary.sram_readback_settled(
        bank=0, read_edge=81, edge=82, address=63, mbist=True, data=0,
    )
    assert _point_counts(auxiliary, "SRAM", "mbist_readback_bank")["meta"] == 1
