"""Coverage model definition selftest (replaces the temporary API probe).

Validates the declared functional coverage model in ut_project/coverage.py:
traceability accounting, group/cross/bin schema, auxiliary capture=False group
isolation, and pure classification helpers.  It deliberately does not sample
the formal groups, so it cannot create functional coverage credit.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import toffee


def _load_coverage_module():
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("lqpaddrmodule_coverage", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_definition_structure():
    cov = _load_coverage_module()

    # Accounting consistency: 8 behaviour groups, 8 requirements, 14 checkpoints,
    # 14 active scenarios, out-of-domain scenarios excluded from positive bins.
    cov.assert_traceability()

    assert len(cov.FORMAL_GROUP_DEFS) == 8
    assert len(cov.CHECKPOINTS) == 14
    assert len(cov.ACTIVE_SCENARIOS) == 14
    assert set(cov.FORMAL_GROUP_DEFS) == set(cov.FORMAL_TRACEABILITY)

    for name, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        assert schema["name"] == name
        assert schema["goal"] == 100.0
        assert schema["points"], f"{name} has no coverage points"
        for point in schema["points"]:
            assert point["bins"], f"{name}.{point['name']} has no bins"
            assert point["goal"] == 100.0
            assert point["description"], f"{name}.{point['name']} missing checkpoint description"
        # Every formal point must be sampleable via the module helpers; a custom
        # description must carry at least one declared checkpoint/requirement ID.
        assert any(cid in definition.description for cid in cov.CHECKPOINTS), name

    match_schema = cov.MATCH_GROUP.to_dict()
    cross_points = {tuple(cross["points"]) for cross in match_schema["crosses"]}
    assert ("query_port", "result_class") in cross_points

    # Pure classification helpers: disjoint result domains and key boundaries.
    slot_keys = {0: 0x1234, 11: 0x5678, 12: 0x5678, 95: 0x0000}
    assert cov.expected_match_mask(slot_keys, 0x5678) == (1 << 11) | (1 << 12)
    assert cov.classify_match_result(0x5678, slot_keys) == cov.MATCH_CROSS_BANK_HIT
    assert cov.classify_match_result(0x1234, slot_keys) == cov.MATCH_SINGLE_HIT
    assert cov.classify_match_result(0x0000, slot_keys) == cov.MATCH_BOUNDARY_KEY_HIT
    assert cov.classify_match_result(0x9ABC, slot_keys) == cov.MATCH_NO_HIT
    single_bit_slots = {0: 0x0002}
    assert cov.classify_match_result(0x0003, single_bit_slots) == cov.MATCH_SINGLE_BIT_DIFF_MISS
    assert cov.classify_key_boundary(0x0000, slot_keys) == cov.KEY_BOUNDARY_ZERO
    assert cov.classify_key_boundary(0xFFFF, slot_keys) == cov.KEY_BOUNDARY_FFFF
    assert cov.classify_key_boundary(0x0001, slot_keys) == cov.KEY_BOUNDARY_BIT0_DIFF
    assert cov.classify_key_boundary(0x9234, slot_keys) == cov.KEY_BOUNDARY_BIT15_DIFF
    assert cov.classify_key_boundary(0x9ABC, slot_keys) == cov.KEY_BOUNDARY_OTHER

    assert cov.classify_write_addr(0) == cov.DOMAIN_LEGAL_SLOT_0
    assert cov.classify_write_addr(95) == cov.DOMAIN_LEGAL_SLOT_95
    assert cov.classify_write_addr(12) == cov.DOMAIN_LEGAL_BANK_LOW
    assert cov.classify_write_addr(11) == cov.DOMAIN_LEGAL_BANK_HIGH
    assert cov.classify_write_addr(13) == cov.DOMAIN_LEGAL_INTERIOR
    assert cov.enabled_port_mask([0, 2]) == 0b101
    assert cov.normalize_query_port("release2") == 3
    assert cov.normalize_query_port("viol1") == 1
    assert cov.classify_concurrent_ports([0, 1, 2]) == cov.DOMAIN_CONCURRENT_THREE
    assert cov.classify_written_scope(0) == cov.INIT_SCOPE_NO_SLOTS
    assert cov.classify_written_scope(5) == cov.INIT_SCOPE_PARTIAL
    assert cov.classify_written_scope(96) == cov.INIT_SCOPE_FULL_POOL

    # Auxiliary self-check group: capture=False, local assertion only.  Exhaust
    # all control kinds/verdicts and confirm the local report reaches 100%.
    aux = cov.create_aux_selfcheck_group()
    cov.sample_selfcheck(aux, control_kind=cov.SELFCHECK_EXACT_MODEL,
                         verdict=cov.SELFCHECK_EXACT_ACCEPTED)
    for kind in range(1, 8):
        cov.sample_selfcheck(aux, control_kind=kind,
                             verdict=cov.SELFCHECK_WRONG_REJECTED)
    report = aux.report()
    assert report["samples"] == 8
    assert report["covered"] is True
    assert report["goal_met"] is True
    aux.assert_coverage()
    with pytest.raises(ValueError):
        cov.create_aux_selfcheck_group(capture=True)

    # Formal groups instantiated with no samples: schema names and bin counts
    # must equal the declared definitions, and the auxiliary group must stay out
    # of the formal report (capture=False isolation).
    formal = cov.create_formal_groups(capture=False)
    assert set(formal) == set(cov.FORMAL_GROUP_DEFS)
    for name, group in formal.items():
        report = group.report()
        schema = group.definition.to_dict()
        assert report["schema"]["name"] == name
        assert report["instance"] == name
        assert report["samples"] == 0
        assert report["points"] and len(report["points"]) == len(schema["points"])
        schema_points = {point["name"]: point for point in schema["points"]}
        assert {point["name"] for point in report["points"]} == set(schema_points)
        for point_report in report["points"]:
            point_schema = schema_points[point_report["name"]]
            assert set(point_report["counts"]) == {b["name"] for b in point_schema["bins"]}
            assert all(count == 0 for count in point_report["counts"].values())
    assert cov.AUX_SELFCHECK_GROUP.name not in formal
