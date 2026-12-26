import re
from pathlib import Path

import pytest
import yaml

from suites.memblock.dcache.testbenches.dcache_ecc_detect.coverage import ucagent as coverage


from suites.memblock.dcache import ROOT as PROJECT_ROOT
DESIGN_PATH = PROJECT_ROOT / "docs/spec/design/dcache_ecc_detect-ucagent.md"
VERIFICATION_PATH = PROJECT_ROOT / "docs/spec/verification/dcache_ecc_detect-ucagent.md"
TESTS_DIR = Path(__file__).resolve().parent


def load_contract(path, kind):
    text = path.read_text(encoding="utf-8")
    for block in re.findall(r"```yaml\s*\n(.*?)\n```", text, re.S):
        data = yaml.safe_load(block)
        if (
            isinstance(data, dict)
            and data.get("kind") == kind
            and data.get("dut") == "DCacheEccDetect"
        ):
            return data
    raise AssertionError(f"missing kind: {kind} block in {path}")


@pytest.mark.selftest
def test_specification_and_coverage_consistency():
    design = load_contract(DESIGN_PATH, "design")
    verification = load_contract(VERIFICATION_PATH, "verification")

    requirements = {item["id"]: item for item in design["requirements"]}
    checkpoints = {item["id"]: item for item in design["checkpoints"]}
    scenarios = {item["id"]: item for item in verification["scenarios"]}
    matrix = verification["behavior_matrix"]

    matrix_ids = [item["id"] for item in matrix]
    assert len(matrix_ids) == len(set(matrix_ids))

    group_membership = {}
    for group in design["behavior_groups"]:
        for requirement in group["requirements"]:
            assert requirement in requirements
            assert requirement not in group_membership
            group_membership[requirement] = group["id"]
    assert set(group_membership) == set(requirements)

    planned_ids = set()
    for cell in matrix:
        assert cell["status"] == "planned"
        assert cell["scenario"] in scenarios
        assert cell["checkpoint"] in checkpoints
        scenario = scenarios[cell["scenario"]]
        checkpoint = checkpoints[cell["checkpoint"]]
        assert scenario["status"] == "active"
        assert scenario["requirement"] == checkpoint["requirement"]
        assert scenario["requirement"] in requirements
        planned_ids.add(cell["id"])

    active_scenario_ids = {
        scenario_id
        for scenario_id, scenario in scenarios.items()
        if scenario["status"] == "active"
    }
    covered_scenarios = {cell["scenario"] for cell in matrix if cell["status"] == "planned"}
    covered_checkpoints = {
        cell["checkpoint"] for cell in matrix if cell["status"] == "planned"
    }
    assert active_scenario_ids == covered_scenarios
    assert set(checkpoints) == covered_checkpoints

    test_source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(TESTS_DIR.glob("test_*.py"))
        if path.name != Path(__file__).name
    )
    referenced_ids = set(re.findall(r"[\"'](M-[A-Z0-9-]+)[\"']", test_source))
    assert planned_ids <= referenced_ids

    flattened = set()
    for definition in coverage.DEFS.values():
        for point in definition.points:
            for entry in re.findall(r"\[([^\]]*)\]", point.description or ""):
                flattened.update(re.findall(r"CK-[A-Z0-9-]+", entry))
    assert set(checkpoints) <= flattened
