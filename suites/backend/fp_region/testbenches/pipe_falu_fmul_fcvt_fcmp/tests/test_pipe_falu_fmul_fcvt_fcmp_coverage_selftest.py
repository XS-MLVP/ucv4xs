"""Coverage-definition self-checks (harness only, not DUT functional credit).

These tests never compare DUT behaviour.  They prove that the functional
coverage model in ``ut_project/coverage.py``:

* imports with the installed Toffee API and exposes one group per behaviour
  family with per-point bins and goals;
* references only checkpoints/scenarios declared in the verification spec, and
  accounts for every declared checkpoint as either modelled or explicitly open;
* observes only real exported top-level ports (checked against the generated
  native DUT wrapper);
* binds its passive sampling interface to the real native DUT without reading or
  driving the design.

Passing this file never means a bin hit or a functional pass; later stages still
need legal stimulus, independent comparison and a real full run.
"""

import ast
import importlib.util
import re
import sys
from pathlib import Path

import pytest


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_coverage():
    """Load ``ut_project/coverage.py`` by path so it is not shadowed."""
    path = _project_root() / "coverage.py"
    spec = importlib.util.spec_from_file_location("ut_functional_coverage", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load coverage model at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_definitions_are_complete():
    """Every functional group has named points, bins, descriptions and a goal."""
    cov = _load_coverage()

    groups = cov.FUNCTIONAL_COVER_GROUPS
    assert len(groups) == 11, "expected one group per design behaviour family"

    names = {group.name for group in groups}
    assert len(names) == len(groups), "duplicate cover-group names"
    assert names == set(cov.GROUP_SPECS), (names, set(cov.GROUP_SPECS))

    for group in groups:
        assert 0.0 < group.goal <= 100.0, (group.name, group.goal)
        assert group.points, f"{group.name!r} has no points"
        for point in group.points:
            assert point.source, f"{group.name}.{point.name} has no source port"
            assert point.bins, f"{group.name}.{point.name} has no bins"
            assert point.description, f"{group.name}.{point.name} has no description"
            assert 0.0 < point.goal <= 100.0, (group.name, point.name, point.goal)


@pytest.mark.selftest
def test_coverage_checkpoint_accounting():
    """Declared checkpoints are exactly modelled checkpoints plus open ones."""
    cov = _load_coverage()

    design = (
        _project_root() / "docs" / "spec" / "design"
        / "IssuePipeFaluFmulFcvtFcmp.md"
    ).read_text(encoding="utf-8")
    verification = (
        _project_root() / "docs" / "spec" / "verification"
        / "IssuePipeFaluFmulFcvtFcmp.md"
    ).read_text(encoding="utf-8")
    declared_checkpoints = set(
        re.findall(r"\bC-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", design)
    )
    declared_scenarios = set(
        re.findall(r"\bS-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", verification)
    )
    assert declared_checkpoints, "design spec declares no checkpoints"
    assert declared_scenarios, "verification spec declares no scenarios"

    documented_checkpoints: set[str] = set()
    documented_scenarios: set[str] = set()
    modelled_checkpoints: set[str] = set()
    for group in cov.FUNCTIONAL_COVER_GROUPS:
        documented_checkpoints.update(
            re.findall(r"\bC-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", group.description)
        )
        documented_scenarios.update(
            re.findall(r"\bS-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", group.description)
        )
        for point in group.points:
            modelled_checkpoints.update(
                re.findall(r"\bC-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", point.description)
            )
            documented_checkpoints.update(
                re.findall(r"\bC-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", point.description)
            )
            documented_scenarios.update(
                re.findall(r"\bS-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", point.description)
            )

    unknown = sorted(documented_checkpoints - declared_checkpoints)
    assert not unknown, (
        f"coverage references undeclared checkpoints: {unknown}; "
        f"declared={sorted(declared_checkpoints)}; "
        f"spec_len={len(verification)} spec_head={verification[:120]!r}"
    )
    unknown_s = sorted(documented_scenarios - declared_scenarios)
    assert not unknown_s, f"coverage references undeclared scenarios: {unknown_s}"

    missing = sorted(declared_checkpoints - modelled_checkpoints - cov.OPEN_CHECKPOINTS)
    assert not missing, f"active checkpoints with no coverage model: {missing}"

    # OPEN checkpoints must really be declared, and must not be binned as points.
    for checkpoint in cov.OPEN_CHECKPOINTS:
        assert checkpoint in declared_checkpoints, checkpoint
    assert cov.OPEN_CHECKPOINTS.isdisjoint(modelled_checkpoints), (
        "open checkpoint modelled as a bin",
        sorted(cov.OPEN_CHECKPOINTS & modelled_checkpoints),
    )


@pytest.mark.selftest
def test_coverage_observes_real_ports():
    """Every sampled source is a real exported top-level port."""
    cov = _load_coverage()

    wrapper = (
        _project_root() / "dut" / "IssuePipeFaluFmulFcvtFcmp" / "__init__.py"
    ).read_text(encoding="utf-8")
    real_ports = set(re.findall(r"self\.([A-Za-z0-9_]+) = xsp\.XData", wrapper))
    assert real_ports, "could not extract native DUT port names"

    used = set(cov.all_observed_fields())
    missing = sorted(used - real_ports)
    assert not missing, f"coverage samples non-existent ports: {missing}"

    for group in cov.FUNCTIONAL_COVER_GROUPS:
        for point in group.points:
            assert point.source in real_ports, (group.name, point.name, point.source)


@pytest.mark.selftest
def test_coverage_groups_instantiate_cleanly():
    """All functional groups instantiate; self-check group is capture=False."""
    cov = _load_coverage()

    built = cov.instantiate_functional_coverage("selfcheck")
    assert len(built) == len(cov.FUNCTIONAL_COVER_GROUPS)
    instances = [group.instance for group in built]
    assert len(instances) == len(set(instances)), "duplicate coverage instances"

    selfcheck = cov.SELFCHECK_GROUP.instantiate("selfcheck.sample", capture=False)
    assert getattr(selfcheck, "_capture", None) is False, "self-check must not capture"
    functional = cov.FUNCTIONAL_COVER_GROUPS[0].instantiate("selfcheck.capture")
    assert getattr(functional, "_capture", None) is True


@pytest.mark.selftest
def test_coverage_binds_real_native_ports(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """The passive sampling interface binds to the real native DUT ports."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    cov = _load_coverage()

    native_dut.InitClock("clock")
    native_dut.reset.value = 1
    native_dut.Step(2)
    native_dut.reset.value = 0
    native_dut.Step(1)

    fields = {
        name: getattr(native_dut, name) for name in cov.all_observed_fields()
    }
    groups = cov.build_functional_coverage(
        native_dut.clock, fields, instance_prefix="bindcheck"
    )
    assert len(groups) == len(cov.FUNCTIONAL_COVER_GROUPS)
    for group in groups:
        assert getattr(group, "_binding", None) is not None, (
            group.instance,
            "sampling interface did not bind",
        )

    selfcheck = cov.build_selfcheck_coverage(
        native_dut.clock, instance_prefix="bindcheck"
    )
    assert getattr(selfcheck, "_capture", None) is False
    assert getattr(selfcheck, "_binding", None) is not None


@pytest.mark.selftest
def test_coverage_sampling_phases_are_declared():
    """Every group documents its real trigger, phase, legality and comparison."""
    cov = _load_coverage()

    names = {group.name for group in cov.FUNCTIONAL_COVER_GROUPS}
    assert set(cov.SAMPLING_PHASES) == names, (
        set(cov.SAMPLING_PHASES),
        names,
    )
    for name, info in cov.SAMPLING_PHASES.items():
        for key in ("trigger", "phase", "valid_condition", "comparison"):
            assert info.get(key), (name, key)
        assert info["trigger"] == "RisingEdge(clock)", (name, info["trigger"])

    # The task calls out these pipeline phases explicitly.
    assert "ex_1" in cov.SAMPLING_PHASES["alu"]["phase"]
    assert "ex_2" in cov.SAMPLING_PHASES["mul"]["phase"]
    assert "ex_3" in cov.SAMPLING_PHASES["cvt"]["phase"]
    assert "ex_3" in cov.SAMPLING_PHASES["cmp"]["phase"]
    assert "WbNext" in cov.SAMPLING_PHASES["writeback"]["phase"]
    assert "single-cycle" in cov.SAMPLING_PHASES["accept"]["phase"]
    assert "combinational" in cov.SAMPLING_PHASES["wakeup"]["phase"]


@pytest.mark.selftest
def test_coverage_weights_goals_and_cross_policy():
    """Points keep default weight/overlap; no crosses are fabricated."""
    cov = _load_coverage()

    for group in cov.FUNCTIONAL_COVER_GROUPS:
        assert group.crosses == (), (group.name, group.crosses)
        assert group.goal == cov.COVERAGE_GOAL, (group.name, group.goal)
        for point in group.points:
            assert point.weight == 1, (group.name, point.name, point.weight)
            assert point.goal == cov.COVERAGE_GOAL, (group.name, point.name, point.goal)
    assert "no crosses" in cov.CROSS_POLICY


@pytest.mark.selftest
def test_coverage_module_has_no_dut_access():
    """The coverage model must not import or read the DUT for expected values."""
    source = (_project_root() / "coverage.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any(name == "dut" or name.startswith("dut.") for name in imported), (
        imported
    )
    assert "native_dut" not in source
    assert "dut." not in source, "coverage model must not read DUT values"
