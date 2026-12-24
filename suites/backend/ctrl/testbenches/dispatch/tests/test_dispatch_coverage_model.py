"""Self-check of the Dispatch functional-coverage model.

The test uses the real native DUTDispatch fixture, instantiates the formal
groups, drives legal idle cycles and samples the real output pins through
the same `sample_all` entry that the scenario tests use.  A passing run only
shows that registration and the sampling path are connected: it does not
close any scenario and does not claim DUT behaviour.
"""

import importlib.util
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_model():
    """Return the one project coverage model shared with the live environment.

    Reusing the same module object matters: the environment registers these
    formal group instances for every functional case, and the managed node
    below must sample the same counters rather than a second, shadow copy.
    """

    import sys

    path = ROOT / "coverage.py"
    name = "dispatch_coverage_model"
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


def _idle_inputs(dut):
    """Drive a legal idle front end: no valid lane, everything can accept."""

    for lane in range(8):
        getattr(dut, "io_fromRename_%d_valid" % lane).value = 0
    # The native top exposes one shared IQ ready input, not per-port ready.
    getattr(dut, "io_toIssueQueues_0_ready").value = 1
    getattr(dut, "io_enqRob_canAccept").value = 1
    getattr(dut, "io_enqRob_isEmpty").value = 1
    getattr(dut, "io_toLsqEnqCtrl_lsqEnqIO_recoverStall").value = 0


def _numeric_leaves(node):
    if isinstance(node, bool):
        return []
    if isinstance(node, (int, float)):
        return [node]
    if isinstance(node, dict):
        out = []
        for value in node.values():
            out.extend(_numeric_leaves(value))
        return out
    if isinstance(node, (list, tuple)):
        out = []
        for value in node:
            out.extend(_numeric_leaves(value))
        return out
    return []


@pytest.mark.selftest
def test_formal_groups_register_and_sample(dispatch__dut):
    """All declared groups exist; formal groups sample real pins and count."""

    dut = dispatch__dut
    model = _load_model()

    assert len(model.BEHAVIOUR_GROUP_IDS) == 10, model.BEHAVIOUR_GROUP_IDS
    assert "G-SCOPE" in model.BEHAVIOUR_GROUP_IDS
    assert "G-SCOPE" in model.DEFERRED_GROUPS
    assert len(model.group_definition_names()) == 9

    # A selftest must not toggle managed capture for later real tests.  The
    # counters are process-wide and shared with every scenario case, so this
    # selftest must never reset them: wiping them here would delete the
    # functional coverage collected by earlier real-DUT cases.
    groups = model.instantiate_formal_groups(register=False)
    before = {name: int(group.report()["samples"]) for name, group in groups.items()}
    assert set(groups) == set(model.GROUP_DEFS)
    assert len(groups) == 9

    # Static traceability: every formal point names a real checkpoint ID.
    for name, definition in model.GROUP_DEFS.items():
        points = definition.points
        assert points, name
        for point in points:
            assert "C-" in point.description, (name, point.name)
            assert len(point.bins) >= 2, (name, point.name)
            assert point.name in model.POINT_FIELDS[name]

    # Every declared observation field must exist on the real native DUT.
    for fields in model.POINT_FIELDS.values():
        for pin in fields.values():
            assert hasattr(dut, pin), pin

    _idle_inputs(dut)
    dut.Step(1)
    for _ in range(3):
        assert model.sample_all(dut, groups) is groups
        dut.Step(1)

    for name, group in groups.items():
        report = group.report()
        assert isinstance(report, dict) and report, name
        values = _numeric_leaves(report)
        assert values, name
        assert max(values) > 0, (name, report)
        # The managed runner pauses formal sampling inside selftest nodes, so
        # this node cannot assert on the sample delta; the envcheck node below
        # (not a selftest) covers the live delta assertion.


@pytest.mark.selftest
def test_capture_false_selftest_group_is_separate(dispatch__dut):
    """The auxiliary group samples locally but is declared capture=False."""

    dut = dispatch__dut
    model = _load_model()
    group = model.make_selfcheck_group()
    dut.Step(1)
    group.sample({"route_port0_valid": int(getattr(dut, "io_toIssueQueues_0_valid").value)})
    report = group.report()
    assert isinstance(report, dict) and report
    assert max(_numeric_leaves(report)) >= 1
    assert "dispatch.coverage_selftest" not in model.GROUP_DEFS


@pytest.mark.selftest
def test_checkpoint_ledger_and_point_semantics():
    """Every design checkpoint is in the ledger and described by a point.

    This is an accounting check, not a behavioural check.  It also records
    the default goal/weight/ignore semantics we rely on: no point lowers its
    goal, no point is weighted, and no bin is ignored.
    """

    model = _load_model()
    design = (ROOT / "docs/spec/design/Dispatch.md").read_text(encoding="utf-8")
    design_ids = set(re.findall(r"^\s*- id: (C-[A-Z0-9-]+)", design, re.M))
    assert len(design_ids) == 64, len(design_ids)

    ledger = set()
    for _requirements, checkpoints in model.GROUP_METADATA.values():
        ledger.update(checkpoints)
    assert ledger == design_ids, (design_ids - ledger, ledger - design_ids)

    described = set()
    for name, definition in model.GROUP_DEFS.items():
        point_names = [point.name for point in definition.points]
        assert len(point_names) == len(set(point_names)), name
        for point in definition.points:
            hits = [cid for cid in design_ids
                    if point.description.startswith(cid)]
            assert len(hits) == 1, (name, point.name, point.description)
            described.add(hits[0])
            assert getattr(point, "goal", 100) == 100, (name, point.name)
            assert getattr(point, "weight", 1) == 1, (name, point.name)
            assert not getattr(point, "ignore", False), (name, point.name)
    assert described == design_ids, design_ids - described


@pytest.mark.envcheck
def test_managed_functional_coverage_registers(dispatch__dut):
    """Managed registration path only; no DUT behaviour is claimed.

    This node is intentionally not a selftest, because the managed runner
    pauses formal functional sampling for selftest nodes.  It drives legal
    idle cycles, samples the formal groups and checks that the real sampling
    path produces counts.  The resulting run manifest is the evidence that
    the formal groups reached the functional-coverage database.
    """

    dut = dispatch__dut
    model = _load_model()
    groups = model.instantiate_formal_groups()
    # Never reset the shared group counters here: this node can run after the
    # real-DUT scenario cases, and resetting would discard their samples and
    # leave the run report with only these three synthetic idle samples.
    before = {name: int(group.report()["samples"]) for name, group in groups.items()}

    _idle_inputs(dut)
    dut.Step(1)
    for _ in range(3):
        model.sample_all(dut, groups)
        dut.Step(1)

    for name, group in groups.items():
        report = group.report()
        assert isinstance(report, dict) and report, name
        values = _numeric_leaves(report)
        assert values, name
        assert max(values) > 0, (name, report)
        assert int(report["samples"]) >= before[name] + 3, (name, report["samples"])
