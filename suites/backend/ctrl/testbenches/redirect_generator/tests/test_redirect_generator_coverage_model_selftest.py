"""Self-check for the RedirectGenerator coverage-model definitions.

This module validates that the coverage definitions import, that the formal and
private self-check group sets are exactly the specified ones, and that every
group can be instantiated with the required capture semantics. It is marked selftest and does
not provide DUT functional credit; it neither advances the DUT nor claims any
scenario pass.
"""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COVERAGE_MODULE_PATH = ROOT / "coverage.py"


def _load_coverage_model():
    spec = importlib.util.spec_from_file_location("rg_coverage_model", COVERAGE_MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_group_definitions_are_consistent():
    mod = _load_coverage_model()
    assert mod.validate_group_definitions()
    assert len(mod.CHECKPOINT_IDS) == 39
    assert set(mod.CK_FP_TO_GROUP) == set(mod.CHECKPOINT_IDS)
    assert set(mod.COVERAGE_MODEL_AUDIT) >= {
        "goal",
        "hit_threshold",
        "weight",
        "ignore_illegal_masked",
        "crosses",
        "revision",
    }
    assert tuple(g.name for g in mod.FORMAL_GROUPS) == (
        "G-INPUT",
        "G-SELECT",
        "G-GATING",
        "G-PIPELINE",
        "G-FLUSH-SUPPRESS",
        "G-FLUSH-WINDOW",
        "G-ROBFLUSH",
        "G-RESET",
    )
    assert tuple(g.name for g in mod.AUX_GROUPS) == (
        "AUX-INPUT-STABLE",
        "AUX-SELECT-ORACLE",
        "AUX-WINDOW-MODEL",
    )
    for name, meta in mod.GROUP_METADATA.items():
        assert meta["capture"] == (name.startswith("G-"))


@pytest.mark.selftest
def test_groups_instantiate_with_capture_semantics():
    mod = _load_coverage_model()
    groups = mod.instantiate_all("selftest-defs")
    assert set(groups) == {g.name for g in mod.ALL_GROUPS}
    for group in mod.FORMAL_GROUPS:
        assert groups[group.name]._capture is True
    for group in mod.AUX_GROUPS:
        assert groups[group.name]._capture is False


@pytest.mark.selftest
def test_every_checkpoint_has_sampling_entry():
    """Every spec checkpoint maps to a group and an executable sample entry."""
    mod = _load_coverage_model()
    groups = mod.instantiate_all("selftest-checkpoints")
    observation = {}
    for checkpoint_id in mod.CHECKPOINT_IDS:
        mod.sample_checkpoint(groups, checkpoint_id, observation)
    assert len(mod.CHECKPOINT_IDS) == 39

