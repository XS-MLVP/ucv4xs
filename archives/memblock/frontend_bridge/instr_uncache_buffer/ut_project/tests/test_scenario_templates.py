"""Consistency self-check for active-scenario test entry traceability.

This is verification-infrastructure evidence only (marked `selftest`). It
verifies that every active scenario declared in the verification spec has a
registered test entry in the declared test path with a real
`@pytest.mark.scenario(...)` link, and that non-active scenarios are not
mapped to runnable scenario entries. It does not execute the DUT, does not
replace independent expected values or comparison, and is not DUT functional
evidence.
"""

import ast
import re
from pathlib import Path

import pytest
import yaml

import coverage as cov

TESTS_DIR = Path(__file__).resolve().parent
SPEC_DIR = TESTS_DIR.parent / "docs" / "spec"
VERIFICATION_SPEC = SPEC_DIR / "verification" / "InstrUncacheBuffer.md"
DESIGN_SPEC = SPEC_DIR / "design" / "InstrUncacheBuffer.md"


def _load_yaml_block(path, kind):
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\s*\n(.*?)```", text, re.S)
    for block in blocks:
        data = yaml.safe_load(block)
        if (
            isinstance(data, dict)
            and data.get("kind") == kind
            and data.get("dut") == cov.DUT_NAME
        ):
            return data
    raise AssertionError(f"no {kind} YAML block for {cov.DUT_NAME} in {path}")


def _scenario_marks():
    """Map test function node name -> scenario IDs from all registered tests."""
    marks = {}
    function_nodes = {}
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if not isinstance(dec, ast.Call):
                    continue
                func = dec.func
                if not (
                    isinstance(func, ast.Attribute)
                    and func.attr == "scenario"
                ):
                    continue
                ids = []
                for arg in dec.args:
                    if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                        raise AssertionError(
                            f"scenario mark in {path.name}::{node.name} must use string IDs"
                        )
                    if not arg.value.strip():
                        raise AssertionError(
                            f"empty scenario ID in {path.name}::{node.name}"
                        )
                    ids.append(arg.value)
                key = f"{path.name}::{node.name}"
                marks.setdefault(key, []).extend(ids)
                function_nodes[key] = node
    return marks, function_nodes


def _is_known_empty_template(node):
    """True when a test body is only an immediate fail/pass/constant assert/None."""
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr):
        value = body[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            body = body[1:]
    if not body:
        return True
    if len(body) != 1:
        return False
    stmt = body[0]
    if isinstance(stmt, ast.Pass):
        return True
    if isinstance(stmt, ast.Return) and (
        stmt.value is None
        or (isinstance(stmt.value, ast.Constant) and stmt.value.value is None)
    ):
        return True
    if isinstance(stmt, ast.Assert) and isinstance(stmt.test, ast.Constant):
        return True
    if isinstance(stmt, ast.Raise):
        exc = stmt.exc
        if isinstance(exc, ast.Call):
            exc = exc.func
        if isinstance(exc, ast.Name) and exc.id == "AssertionError":
            return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
        func = stmt.value.func
        if isinstance(func, ast.Attribute) and func.attr == "fail":
            return True
    return False


def _calls_env_helper(node):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name):
            if sub.value.id == "env":
                return True
    return False


@pytest.mark.selftest
def test_active_scenarios_map_to_registered_test_entries():
    verification = _load_yaml_block(VERIFICATION_SPEC, "verification")
    scenarios = {row["id"]: row for row in verification["scenarios"]}
    active = {
        sid for sid, row in scenarios.items() if row["status"] == "active"
    }
    nonactive = set(scenarios) - active

    assert len(active) == 13, sorted(active)
    assert active == set(cov.ACTIVE_SCENARIOS)
    assert nonactive == set(cov.DEFERRED_SCENARIOS)

    marks, nodes = _scenario_marks()
    marked_ids = {sid for ids in marks.values() for sid in ids}
    assert marked_ids == active, (
        "active scenarios without test entry: "
        f"{sorted(active - marked_ids)}; non-active scenarios tagged: "
        f"{sorted(marked_ids - active)}"
    )
    for sid in active:
        entries = [name for name, ids in marks.items() if sid in ids]
        assert entries, f"active scenario {sid} has no @pytest.mark.scenario entry"
        assert any(
            not _is_known_empty_template(nodes[name]) and _calls_env_helper(nodes[name])
            for name in entries
        ), f"active scenario {sid} has only empty/non-env entries: {entries}"


@pytest.mark.selftest
def test_nonactive_scenarios_have_no_runnable_entries():
    verification = _load_yaml_block(VERIFICATION_SPEC, "verification")
    scenarios = {row["id"]: row for row in verification["scenarios"]}
    nonactive = {
        sid for sid, row in scenarios.items() if row["status"] != "active"
    }
    assert nonactive, "expected deferred/out-of-domain scenarios in the spec"

    marks, _ = _scenario_marks()
    tagged = {sid for ids in marks.values() for sid in ids}
    assert not (tagged & nonactive), sorted(tagged & nonactive)


@pytest.mark.selftest
def test_active_scenario_definitions_are_complete():
    verification = _load_yaml_block(VERIFICATION_SPEC, "verification")
    design = _load_yaml_block(DESIGN_SPEC, "design")
    requirement_ids = {row["id"] for row in design["requirements"]}
    matrix = {row["scenario"]: row for row in verification["behavior_matrix"]}

    for row in verification["scenarios"]:
        sid = row["id"]
        assert row["status"] in {"active", "deferred", "out-of-domain"}
        if row["status"] != "active":
            assert str(row.get("reason") or "").strip(), sid
            continue
        assert row["requirement"] in requirement_ids, (sid, row["requirement"])
        for field in ("stimulus", "expected", "oracle", "completion"):
            assert str(row.get(field) or "").strip(), (sid, field)
        assert sid in matrix, f"active scenario {sid} missing from behavior_matrix"
        assert str(matrix[sid].get("outcome") or "").strip(), sid
