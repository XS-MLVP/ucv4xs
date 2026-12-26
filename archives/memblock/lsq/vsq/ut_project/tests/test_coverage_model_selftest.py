"""Coverage-model self-checks for VirtualStoreQueue.

These checks validate structural traceability, local sampling helpers and the
capture=False auxiliary group. They do not claim DUT functional coverage credit.
"""

import importlib.util
from pathlib import Path

import pytest
import toffee


def _load_coverage_model():
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("virtualstorequeue_coverage_model", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_model_traceability_and_local_sampling():
    model = _load_coverage_model()
    assert len(model.FORMAL_GROUP_DEFS) == 9
    assert len(model.CHECKPOINT_IDS) == 17
    serialized = repr({name: group_def.to_dict() for name, group_def in model.FORMAL_GROUP_DEFS.items()})
    for checkpoint in model.CHECKPOINT_IDS:
        assert checkpoint in serialized, f"missing checkpoint traceability: {checkpoint}"
    assert set(model.GROUP_SAMPLING_CONTRACT) == set(model.FORMAL_GROUP_DEFS)
    assert model.COVERAGE_MODEL_POLICY["default_goal"] == 100.0
    for group_id, group_def in model.FORMAL_GROUP_DEFS.items():
        assert group_def.goal == 100.0, group_id
        for point in group_def.points:
            assert point.goal == 100.0 and point.weight == 1, (group_id, point.name)
    groups = model.instantiate_formal_groups()
    assert set(groups) == set(model.FORMAL_GROUP_DEFS)
    for group_id, group in groups.items():
        if group_id == "G-EMPTY":
            assert group.report()["collection_complete"] is True
            continue
        snapshot = {field: model.NO_EVENT for field in model.SNAPSHOT_FIELDS[group_id]}
        if group_id == "G-ADMIT":
            snapshot.update(dispatch_kind=2, snapshot_exposure=1, num_ls_elem=1, redirect_guard=0)
        elif group_id == "G-ENDPTR":
            snapshot.update(end_exposure=0, tail_event=1)
        elif group_id == "G-RESET":
            snapshot.update(reset_outputs_cleared=15)
        group.sample(snapshot)
        report = group.report()
        # Managed formal sampling is paused during selftest by the runner; the
        # report must remain structurally complete and isolated from selftest.
        assert report["samples"] == 0, (group_id, report)
        assert report["collection_complete"] is True, (group_id, report)


@pytest.mark.selftest
def test_auxiliary_capture_false_group_report():
    model = _load_coverage_model()
    report = model.assert_selftest_group()
    assert report["instance"] == model.SELFTEST_INSTANCE
    assert report["samples"] == 2


@pytest.mark.selftest
def test_empty_group_pin_binding_constructs(native_dut):
    model = _load_coverage_model()
    backend = toffee.XCommClockBackend(native_dut.GetXClock())
    execution = model.build_empty_execution(backend, native_dut)
    assert execution is not None
