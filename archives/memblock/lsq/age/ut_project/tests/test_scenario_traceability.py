"""Static scenario-template traceability self-check for AgeDetector_36.

Reconciles the declared active verification scenario IDs with the real
`@pytest.mark.scenario(...)` associations in the registered test path and with
the coverage traceability ledger.  This module never drives the DUT and is
marked `selftest`, so it is not DUT functional evidence.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from coverage import (
    EXPECTED_ACTIVE_SCENARIOS,
    EXPECTED_OUT_OF_DOMAIN,
    coverage_policy_issues,
    coverage_traceability_issues,
    sampling_contract_issues,
)

TESTS_DIR = Path(__file__).resolve().parent


def _scenario_markers_by_function(path: Path):
    """Return {test function name: (scenario ids, is_api)} parsed from source."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    result = {}
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.name.startswith("test"):
            continue
        ids = []
        is_api = False
        for dec in node.decorator_list:
            if isinstance(dec, ast.Attribute) and dec.attr == "api":
                is_api = True
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                if dec.func.attr == "scenario" and dec.args:
                    arg = dec.args[0]
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        ids.append(arg.value)
        if ids or is_api:
            result[node.name] = (tuple(ids), is_api)
    return result


@pytest.mark.selftest
def test_active_scenarios_have_registered_test_entries():
    """Every active scenario has a real test entry; non-active ids stay out."""
    associations = {}
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        associations.update(_scenario_markers_by_function(path))

    mapped = {sid for ids, _ in associations.values() for sid in ids}
    missing = set(EXPECTED_ACTIVE_SCENARIOS) - mapped
    assert not missing, f"active scenarios without test entry: {sorted(missing)}"
    for out_of_domain in EXPECTED_OUT_OF_DOMAIN:
        assert out_of_domain not in mapped, (
            f"non-active scenario must not have a functional template: {out_of_domain}"
        )
    for name, (ids, is_api) in associations.items():
        if is_api:
            assert ids, f"api test {name} missing @pytest.mark.scenario"
            for sid in ids:
                assert sid in EXPECTED_ACTIVE_SCENARIOS, (
                    f"api test {name} links unknown/non-active scenario {sid}"
                )


@pytest.mark.selftest
def test_coverage_traceability_ledger_consistent():
    """Static coverage traceability/sampling/policy ledgers agree (not DUT proof)."""
    assert coverage_traceability_issues() == []
    assert sampling_contract_issues() == []
    assert coverage_policy_issues() == []
