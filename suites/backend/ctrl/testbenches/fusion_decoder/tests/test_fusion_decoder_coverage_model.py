"""Coverage-model self-check.

This is a bookkeeping and schema self-check for ``coverage.py``.  It does not
exercise the DUT and is not DUT functional credit.  It verifies that the
formal groups are traceable to the reviewed checkpoints, that the declarative
coverage schema instantiates, and that the auxiliary group is isolated with
``capture=False``.
"""

import pytest
from toffee import BinKind

import suites.backend.ctrl.testbenches.fusion_decoder.coverage as cov


DESIGN_CHECKPOINTS = {
    "C-ACCEPT",
    "C-CAPTURE",
    "C-DETECT",
    "C-DETECT-ENCODING",
    "C-CLEAR",
    "C-REPLACE-FUTYPE",
    "C-REPLACE-FUOPTYPE",
    "C-REPLACE-LSRC2",
    "C-REPLACE-SRC2TYPE",
    "C-REPLACE-IMM",
    "C-REPLACE-CONST",
    "C-RS2",
    "C-DISABLE",
    "C-RESET",
    "C-WAIT",
    "C-BOUNDARY",
    "C-HINT",
    "C-EMPTY",
    "C-RESET-PAYLOAD",
}


def _all_formal_definitions():
    return cov.FORMAL_SIGNAL_GROUPS + cov.FORMAL_TRANSACTION_GROUPS


@pytest.mark.selftest
def test_formal_groups_are_traceable():
    formal_names = {definition.name for definition in _all_formal_definitions()}
    assert set(cov.GROUP_TRACEABILITY) == formal_names | {"AUX-SELFCHECK"}

    traced_checkpoints = set()
    for definition in _all_formal_definitions():
        trace = cov.GROUP_TRACEABILITY[definition.name]
        assert trace["requirements"], definition.name
        assert trace["checkpoints"], definition.name
        assert trace["scenarios"], definition.name
        assert trace["observation"], definition.name
        assert definition.description
        assert "其他" not in definition.description
        traced_checkpoints.update(trace["checkpoints"])
        for checkpoint in trace["checkpoints"]:
            if checkpoint in cov.DEFERRED_OR_OPEN:
                continue
            texts = [definition.description] + [point.description for point in definition.points]
            assert any(checkpoint in text for text in texts), (definition.name, checkpoint)

    deferred = set(cov.DEFERRED_OR_OPEN)
    assert traced_checkpoints | deferred >= DESIGN_CHECKPOINTS
    for checkpoint, info in cov.DEFERRED_OR_OPEN.items():
        assert info["requirement"]
        assert info["reason"]
        assert info["next_action"]


@pytest.mark.selftest
def test_checkpoint_sampling_reconciliation():
    assert set(cov.CHECKPOINT_SAMPLING) == DESIGN_CHECKPOINTS
    group_names = {definition.name for definition in _all_formal_definitions()}
    for checkpoint, info in cov.CHECKPOINT_SAMPLING.items():
        assert info["status"] in {"active", "deferred", "open"}, checkpoint
        assert info["sampling"], checkpoint
        assert set(info["groups"]) <= group_names, checkpoint
        if info["status"] == "active":
            assert any(
                checkpoint in cov.GROUP_TRACEABILITY[name]["checkpoints"]
                for name in info["groups"]
            ), checkpoint
        else:
            assert checkpoint in cov.DEFERRED_OR_OPEN, checkpoint
            assert info.get("note"), checkpoint


@pytest.mark.selftest
def test_sampling_contract_and_policy():
    group_names = {definition.name for definition in _all_formal_definitions()}
    assert set(cov.SAMPLING_CONTRACT) == group_names
    for name, contract in cov.SAMPLING_CONTRACT.items():
        assert set(contract) == {
            "legal_stimulus",
            "sampling_phase",
            "valid_condition",
            "comparison_location",
        }, name
        assert all(contract.values()), name

    assert set(cov.COVERAGE_POLICY) == {
        "formal_goal",
        "hit_threshold",
        "weight",
        "ignore",
        "cross_scope",
        "auxiliary",
    }
    for definition in _all_formal_definitions():
        assert definition.goal == 100.0, definition.name
        for point in definition.points:
            assert point.goal == 100.0, (definition.name, point.name)
            assert point.weight == 1, (definition.name, point.name)
            assert all(
                spec.kind is not BinKind.IGNORE for spec in point.bins.values()
            ), (definition.name, point.name)
        for cross in definition.crosses:
            assert cross.goal == 100.0, (definition.name, cross.name)
            assert cross.weight == 1, (definition.name, cross.name)
            assert cross.at_least == 1, (definition.name, cross.name)


@pytest.mark.selftest
def test_formal_groups_instantiate_and_have_bins():
    for definition in _all_formal_definitions():
        group = definition.instantiate(f"selftest.{definition.name.lower()}")
        report = group.report()
        assert report["instance"] == f"selftest.{definition.name.lower()}"
        assert report["points"], definition.name
        assert report["crosses"], definition.name
        assert not report["has_illegal"], definition.name
        assert report["samples"] == 0, definition.name

    transaction_names = {definition.name for definition in cov.FORMAL_TRANSACTION_GROUPS}
    assert set(cov.TRANSACTION_SNAPSHOT_FIELDS) == transaction_names
    for definition in cov.FORMAL_TRANSACTION_GROUPS:
        expected = set(cov.TRANSACTION_SNAPSHOT_FIELDS[definition.name])
        actual = {point.name for point in definition.points}
        assert expected == actual, definition.name


@pytest.mark.selftest
def test_aux_group_is_isolated_with_capture_false():
    aux = cov.build_aux_selfcheck()
    assert aux.instance == "fusiondecoder.aux.selfcheck"
    sample = aux.sample(
        {
            "definition_trace_complete": 1,
            "formal_group_instances": 1,
            "formal_aux_isolation": 1,
        }
    )
    assert sample is not None
    report = aux.report()
    assert report["samples"] >= 1
    assert not report["has_illegal"]
    assert report["instance"] == "fusiondecoder.aux.selfcheck"
    assert all(point["coverage"] == 100.0 for point in report["points"])
