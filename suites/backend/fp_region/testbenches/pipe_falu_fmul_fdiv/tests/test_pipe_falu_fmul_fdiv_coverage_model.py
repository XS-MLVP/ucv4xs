"""Coverage-model assembly and traceability self-check.

This is a ``selftest``: it imports the project coverage model, exercises the
``capture=False`` clones of every group so schema/sampling wiring is proven to
assemble, and checks checkpoint/scenario traceability in the source text.  It
does not drive the real DUT and contributes no functional DUT evidence.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

pytestmark = pytest.mark.selftest

COVERAGE_PATH = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"

DESIGN_CHECKPOINTS = (
    "C-ENTRY",
    "C-PIPE",
    "C-BYPASS",
    "C-RDADDR",
    "C-WAKEUP",
    "C-FDIV-BUSY",
    "C-FDIV-COMPLETE",
    "C-RESPONSE",
    "C-SRC-CANCEL",
    "C-FLUSH",
    "C-FLUSH-BOUNDARY",
    "C-RESET",
    "C-SRC12REV",
)

ACTIVE_SCENARIOS = (
    "S-ENTRY-CONT",
    "S-ENTRY-SINGLE",
    "S-ENTRY-FLUSH-SAME",
    "S-PIPE-CONT-FRM",
    "S-PIPE-DYN-FRM",
    "S-PIPE-STALL",
    "S-PIPE-WB-ORDER",
    "S-BYPASS-D0",
    "S-BYPASS-D1",
    "S-BYPASS-HIGH",
    "S-BYPASS-SRCSEL",
    "S-BYPASS-FPREN0",
    "S-RDADDR-REQ",
    "S-RDADDR-GATE",
    "S-WAKEUP-FIXED",
    "S-WAKEUP-FMA-M4",
    "S-WAKEUP-FMUL-M4",
    "S-WAKEUP-NONFIXED",
    "S-WAKEUP-CANCEL",
    "S-FDIV-BUSY-WAIT",
    "S-FDIV-COMPLETE-ID",
    "S-FDIV-AHEAD-WAKEUP",
    "S-RESP-EXCL",
    "S-RESP-SUCCESS0",
    "S-RESP-LAT1",
    "S-CANCEL-LD-MATCH",
    "S-CANCEL-SRC3",
    "S-CANCEL-LOADM4",
    "S-CANCEL-MULTI",
    "S-FLUSH-ENTRY",
    "S-FLUSH-STAGES",
    "S-FLUSH-FDIV",
    "S-FLUSH-YOUNGER",
    "S-FLUSH-COMPETE",
    "S-RESET-INFLIGHT",
    "S-RESET-IDLE",
)

DEFERRED_SCENARIOS = (
    "S-FDIV-COMPLETE-DATA",
    "S-FLUSH-BOUNDARY",
    "S-SRC12REV-PAIR",
)

OPEN_IDS = (
    "OPEN-FDIV-LAT-01",
    "OPEN-FLUSH-SEM-01",
    "OPEN-FP-DATA-01",
    "OP-14",
)

# Stage-15 reachable coverage model (see coverage.py's "Reachability rule"):
# only bins/crosses a legal stimulus can actually drive on exported ports.
SAMPLES = {
    "entry": {
        "entry_action": 1,
        "entry_valid_pattern": 2,
        "entry_action_pattern": 1,
    },
    "pipe": {"ex0_stage": 1, "frm_mode": 1, "wb_latency_class": 1},
    "bypass": {"bypass_delay": 2, "bypass_source": 7, "fp_ren": 1},
    "rdaddr": {"rdaddr_ren": 1, "rdaddr_channel": 3, "rdaddr_gate_reason": 0},
    "wakeup": {
        "m2_source": 4,
        "m4_source": 1,
        "wakeup_busy_gate": 1,
        "wakeup_cancel": 0,
    },
    "fdiv_busy": {"fdiv_ex0_result": 1, "dispatch_path": 1},
    "fdiv_complete": {"completion_kind": 1, "fdiv_identity": 1},
    "response": {
        "is0_response": 3,
        "is1_response": 1,
        "ex0_response": 1,
        "ex1_response": 1,
        "fail_lat1": 1,
    },
    "cancel": {"cancel_lane": 4, "cancel_kind": 1},
    "flush": {"flush_target": 3, "flush_level": 1},
    "reset": {"reset_phase": 2, "post_reset_first": 1},
}

OPEN_SAMPLES = {
    "flush_boundary_obs": {"same_rob_level": 0, "former_nonformer_outcome": 0},
    "src12rev_obs": {"src12rev_control": 0, "swap_pair_result": 0},
    "fdiv_latency_obs": {"completion_gap_bucket": 0, "ahead_gap_bucket": 0},
    "fp_data_obs": {"fp_data_class": 0, "fp_exception_class": 0},
}


def _load_module():
    spec = importlib.util.spec_from_file_location("dut_coverage_model", COVERAGE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_coverage_model_assembles_and_traces_specs():
    module = _load_module()

    assert len(module.FORMAL_GROUP_DEFS) == 11
    assert set(module.CHECKPOINT_TO_GROUP) == set(DESIGN_CHECKPOINTS)
    assert set(module.FORMAL_DEFINITIONS) == set(SAMPLES)
    assert set(module.FORMAL_FIELDS) == set(SAMPLES)
    assert set(module.OPEN_OBSERVATION_GROUPS) == set(module.OPEN_OBSERVATION_FIELDS)

    for name, definition in module.FORMAL_DEFINITIONS.items():
        group = definition.instantiate(f"selftest.{name}", capture=False)
        sample = group.sample(SAMPLES[name])
        assert sample is not None, name
        report = group.report()
        assert report["samples"] == 1, name
        assert report["collection_complete"] is True, name

    for name, definition in module.OPEN_OBSERVATION_GROUPS.items():
        group = definition.instantiate(f"selftest.{name}", capture=False)
        assert group.sample(OPEN_SAMPLES[name]) is not None

    assert callable(module.CoverageModel.sample)
    assert callable(module.CoverageModel.sample_open_observation)
    assert callable(module.CoverageModel.assert_self_check)
    assert callable(module.bind_signal_edge_group)
    assert callable(module.build_execution)

    text = COVERAGE_PATH.read_text(encoding="utf-8")
    missing_checkpoints = [item for item in DESIGN_CHECKPOINTS if item not in text]
    assert not missing_checkpoints, missing_checkpoints
    missing_scenarios = [item for item in ACTIVE_SCENARIOS if item not in text]
    assert not missing_scenarios, missing_scenarios
    missing_deferred = [item for item in DEFERRED_SCENARIOS if item not in text]
    assert not missing_deferred, missing_deferred
    missing_open = [item for item in OPEN_IDS if item not in text]
    assert not missing_open, missing_open


@pytest.mark.parametrize("family", sorted(SAMPLES))
def test_each_formal_group_reports_the_sampled_points(family):
    module = _load_module()
    definitions = module.FORMAL_DEFINITIONS
    group = definitions[family].instantiate(f"selftest.point.{family}", capture=False)
    group.sample(SAMPLES[family])
    report = group.report()
    assert report["samples"] == 1
    assert {point["name"] for point in report["points"]} == set(
        module.FORMAL_FIELDS[family]
    )
