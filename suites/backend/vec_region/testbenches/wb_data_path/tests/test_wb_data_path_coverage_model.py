"""Executable consistency self-check for the WbDataPath coverage model.

This is a ``selftest``: it checks that the declared coverage groups, bins,
checkpoint identifiers and capture flags are internally consistent.  It does
not drive the native DUT and is not functional-coverage credit.
"""

import re

import pytest

from suites.backend.vec_region.testbenches.wb_data_path.coverage import (
    AUX_GROUPS,
    CROSS_POLICY,
    EXCLUDED_FROM_FORMAL_GOAL,
    FORMAL_GROUPS,
    POINT_SPECS,
    SAMPLE_FIELDS,
    TRACEABILITY,
    instantiate_aux,
    instantiate_formal,
    sample_transaction,
)


pytestmark = pytest.mark.selftest


def test_formal_groups_unique_and_fully_traced():
    names = [defn.name for defn in FORMAL_GROUPS]
    assert len(names) == len(set(names)), "duplicate formal coverage group name"
    assert names, "no formal coverage groups declared"
    for defn in FORMAL_GROUPS:
        assert defn.name in TRACEABILITY, f"{defn.name} missing traceability entry"
        entry = TRACEABILITY[defn.name]
        assert entry["checkpoints"], f"{defn.name} missing checkpoint link"
        assert entry["scenarios"], f"{defn.name} missing scenario link"
        assert all(cp.startswith("C-") for cp in entry["checkpoints"])
        assert defn.goal == 100.0, f"{defn.name} goal must be 100 per task contract"
        assert defn.points, f"{defn.name} has no cover points"
        for point in defn.points:
            assert point.bins, f"{defn.name}.{point.name} has no bins"
            assert point.description, f"{defn.name}.{point.name} has no checkpoint description"


def test_every_checkpoint_text_is_present_in_descriptions():
    declared = set()
    pattern = re.compile(r"C-[A-Z0-9]+(?:-[A-Z0-9]+)*")
    for defn in FORMAL_GROUPS + AUX_GROUPS:
        for point in defn.points:
            declared.update(pattern.findall(point.description))
    for entry in TRACEABILITY.values():
        for checkpoint in entry["checkpoints"]:
            assert checkpoint in declared, f"{checkpoint} not referenced by any description"


def test_formal_sample_schema_matches_cover_points():
    formal_names = {defn.name for defn in FORMAL_GROUPS}
    assert set(SAMPLE_FIELDS) == formal_names, "sample schema and formal groups diverge"
    for defn in FORMAL_GROUPS:
        declared = {point.name for point in defn.points}
        assert set(SAMPLE_FIELDS[defn.name]) == declared, (
            f"{defn.name} sample fields do not match cover points"
        )


def test_point_specs_cover_stimulus_phase_validity_and_comparison():
    formal_names = {defn.name for defn in FORMAL_GROUPS}
    assert set(POINT_SPECS) == formal_names, "point specs and formal groups diverge"
    required = {"legal_stimulus", "sampling_phase", "valid_condition", "comparison"}
    for defn in FORMAL_GROUPS:
        spec = POINT_SPECS[defn.name]
        assert required <= set(spec), f"{defn.name} missing point-spec field"
        for key in required:
            assert spec[key].strip(), f"{defn.name}.{key} must be nonempty"
        assert spec["goal"] == defn.goal == 100.0
        assert spec["weight"] == 1
        assert CROSS_POLICY["declared_crosses"] == 0
        assert CROSS_POLICY["reason"].strip()


def test_aux_groups_are_capture_false_and_isolated():
    aux_names = {defn.name for defn in AUX_GROUPS}
    formal_names = {defn.name for defn in FORMAL_GROUPS}
    assert aux_names.isdisjoint(formal_names), "aux and formal groups overlap"
    for defn in FORMAL_GROUPS:
        group = instantiate_formal(defn, f"selftest.{defn.name}")
        assert group._capture is True
    for defn in AUX_GROUPS:
        group = instantiate_aux(defn, f"selftest.{defn.name}")
        assert group._capture is False, f"{defn.name} must use capture=False"


def test_open_and_input_assumption_exclusions():
    status = {name: item["status"] for name, item in EXCLUDED_FROM_FORMAL_GOAL.items()}
    assert status.get("wb0_reset_edge_aux") == "open"
    assert status.get("wen_fact_static") == "out-of-domain"
    assert status.get("wb0_input_contract_aux") == "input-assumption"
    assert EXCLUDED_FROM_FORMAL_GOAL["wb0_reset_edge_aux"]["requirement"] == "R-RESET-EDGE"
    assert EXCLUDED_FROM_FORMAL_GOAL["wen_fact_static"]["requirement"] == "R-OPEN-WEN-FACT"


def test_formal_sampling_api_and_aux_suppresses_capture():
    defn = next(d for d in FORMAL_GROUPS if d.name == "wb0_wen_reg")
    group = instantiate_formal(defn, "selftest.wb0_wen_reg")
    sample_transaction(group, {"lane": 0, "wen_level": 1, "wen_delta": 1})
    assert group._capture is True
    assert group.report()["points"], "formal group report must expose its points"

    aux_defn = next(d for d in AUX_GROUPS if d.name == "wb0_input_contract_aux")
    aux = instantiate_aux(aux_defn, "selftest.wb0_input_contract_aux")
    sample_transaction(aux, {"input_legal": 1})
    assert aux._capture is False, "auxiliary groups must not be registered for formal capture"
    assert aux.report()["points"], "auxiliary group must still support local report()"
