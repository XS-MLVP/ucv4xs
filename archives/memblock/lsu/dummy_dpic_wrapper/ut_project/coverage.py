"""Functional coverage model and sampling interface for DummyDPICWrapper_LrScEvent.

Traceability source: ut_project/docs/spec/design/DummyDPICWrapper_LrScEvent.md
(kind: design) and ut_project/docs/spec/verification/DummyDPICWrapper_LrScEvent.md
(kind: verification). Coverage definitions in this module remain observation
definitions only: declaring a group or hitting a bin does not prove DUT
correctness and does not replace independent comparison in model/checker.

Observation boundary (Q1/Q6, unchanged):
- DUT DummyDPICWrapper_LrScEvent has six input ports and no output ports.
- Its only observable consequence is the DPI-C call
  v_difftest_LrScEvent(bit io_success, byte io_coreid) issued from
  DiffExtLrScEvent.v:25-28 on posedge clock when enable = io_valid & ~reset.
- The current native build recipe uses rtl_defines=[] (DIFFTEST undefined), so
  DiffExtLrScEvent.v:15-31 was not compiled and no DPI call symbol is linked in
  this package. Q1 (target macro config and authoritative DifftestMacros.svh)
  remains open. The active coverage groups below therefore classify only the
  observable/independently-checked input-domain facts from the same monitor
  snapshot that the checker verifies (pin-chain equality and the candidate
  enable rule enable = io_valid & ~reset). They never claim that a DPI call or
  its arguments were observed; that receipt remains an explicit observation
  gap (Q1/Q6) recorded in the verification specification and stage evidence.
- Macro-branch/macro-config groups depend on a confirmed target macro config
  and controlled DifftestMacros.svh source (Q1); their definitions stay here
  at goal 100 but they are deferred and not instantiated/sampled while Q1 is
  open (sample_build_record is never called automatically).
- Sampling phase: inputs are driven stable before clock rising edge; the
  environment monitor records the edge snapshot (RISING_STABLE, clock=1), and
  the same exchange path checks the snapshot against independently derived
  expected pins before calling sample_edge on the immutable snapshot.

Behavior groups, requirements, checkpoints and scenarios covered:
- G-LRSC-CALL-GATE     R-LRSC-001, R-LRSC-002 -> C-LRSC-CALL-ON, C-LRSC-NO-CALL
- G-LRSC-RESET-GATE    R-LRSC-005              -> C-LRSC-RESET-GATE
- G-LRSC-PAYLOAD       R-LRSC-004              -> C-LRSC-PAYLOAD
- G-LRSC-VALID-FIELD   R-LRSC-003              -> C-LRSC-VALID-IGNORED
- G-LRSC-MACRO-CONFIG  R-LRSC-006, R-LRSC-007  -> C-LRSC-MACRO-BRANCH,
                                                   C-LRSC-MACRO-CONFIG
Out-of-domain items (not coverage bins, not silently merged):
- O-LRSC-CTRLEN / S-LRSC-PARENT-CTRLEN: parent control.enable binding.
- O-LRSC-CONSUMER / S-LRSC-CONSUMER-EFFECT: difftest reference side effects.

Sampling ownership:
- Active behavioral groups use the transaction/snapshot sampling path
  (CoverGroupDef + CoverPointDef instantiated per env, registered with the
  Toffee managed capture sink, and sampled by LrScEventEnv.exchange via
  sample_edge(...) after EnvironmentChainChecker accepts the edge snapshot).
- SELFCHECK_GROUP is an auxiliary group used only for local consistency
  assertions; it is never registered with the managed capture sink and never
  contributes DUT functional coverage credit.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


# ---------------------------------------------------------------------------
# Traceability tables (IDs match the verification and design specifications)
# ---------------------------------------------------------------------------

BEHAVIOR_GROUP_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "G-LRSC-CALL-GATE": ("R-LRSC-001", "R-LRSC-002"),
    "G-LRSC-RESET-GATE": ("R-LRSC-005",),
    "G-LRSC-PAYLOAD": ("R-LRSC-004",),
    "G-LRSC-VALID-FIELD": ("R-LRSC-003",),
    "G-LRSC-MACRO-CONFIG": ("R-LRSC-006", "R-LRSC-007"),
}

ALL_REQUIREMENTS: tuple[str, ...] = tuple(
    requirement
    for requirements in BEHAVIOR_GROUP_REQUIREMENTS.values()
    for requirement in requirements
)

CHECKPOINTS: tuple[str, ...] = (
    "C-LRSC-CALL-ON",
    "C-LRSC-NO-CALL",
    "C-LRSC-VALID-IGNORED",
    "C-LRSC-PAYLOAD",
    "C-LRSC-RESET-GATE",
    "C-LRSC-MACRO-BRANCH",
    "C-LRSC-MACRO-CONFIG",
)

REQUIREMENT_CHECKPOINTS: dict[str, tuple[str, ...]] = {
    "R-LRSC-001": ("C-LRSC-CALL-ON",),
    "R-LRSC-002": ("C-LRSC-NO-CALL",),
    "R-LRSC-003": ("C-LRSC-VALID-IGNORED",),
    "R-LRSC-004": ("C-LRSC-PAYLOAD",),
    "R-LRSC-005": ("C-LRSC-RESET-GATE",),
    "R-LRSC-006": ("C-LRSC-MACRO-BRANCH",),
    "R-LRSC-007": ("C-LRSC-MACRO-CONFIG",),
}

ACTIVE_SCENARIOS: tuple[str, ...] = (
    "S-LRSC-CALL-ON",
    "S-LRSC-CALL-CONTINUOUS",
    "S-LRSC-NO-CALL",
    "S-LRSC-PAYLOAD",
    "S-LRSC-RESET-GATE",
    "S-LRSC-VALID-IGNORED",
)

DEFERRED_SCENARIOS: tuple[str, ...] = (
    "S-LRSC-MACRO-CONFIG",
    "S-LRSC-MACRO-BRANCH",
)

SCENARIO_CHECKPOINTS: dict[str, tuple[str, ...]] = {
    "S-LRSC-CALL-ON": ("C-LRSC-CALL-ON",),
    "S-LRSC-CALL-CONTINUOUS": ("C-LRSC-CALL-ON",),
    "S-LRSC-NO-CALL": ("C-LRSC-NO-CALL",),
    "S-LRSC-PAYLOAD": ("C-LRSC-PAYLOAD",),
    "S-LRSC-RESET-GATE": ("C-LRSC-RESET-GATE",),
    "S-LRSC-VALID-IGNORED": ("C-LRSC-VALID-IGNORED",),
    "S-LRSC-MACRO-CONFIG": ("C-LRSC-MACRO-CONFIG",),
    "S-LRSC-MACRO-BRANCH": ("C-LRSC-MACRO-BRANCH",),
}

OUT_OF_DOMAIN_SCENARIOS: dict[str, str] = {
    "S-LRSC-PARENT-CTRLEN": "O-LRSC-CTRLEN",
    "S-LRSC-CONSUMER-EFFECT": "O-LRSC-CONSUMER",
}

# Planned coverpoint/bin identifiers from the verification specification.
PLANNED_COVERPOINTS_BY_CHECKPOINT: dict[str, tuple[str, ...]] = {
    "C-LRSC-CALL-ON": (
        "cp_call_enable",
        "cp_call_time",
        "cp_args",
        "cp_call_consecutive",
    ),
    "C-LRSC-NO-CALL": (
        "cp_gate_valid0",
        "cp_gate_reset1",
        "cp_control_edge",
    ),
    "C-LRSC-VALID-IGNORED": (
        "cp_valid_field0",
        "cp_valid_field1",
    ),
    "C-LRSC-PAYLOAD": (
        "cp_args_success",
        "cp_args_coreid_boundary",
        "cp_args_type_boundary",
    ),
    "C-LRSC-RESET-GATE": (
        "cp_gate_reset1",
        "cp_reset_recovery",
    ),
    "C-LRSC-MACRO-BRANCH": ("cp_macro_branch",),
    "C-LRSC-MACRO-CONFIG": ("cp_macro_config",),
}

# Additional legal-outcome coverpoints that make required cross/withdraw
# obligations explicit without changing goal or removing planned points.
EXTRA_COVERPOINTS_BY_CHECKPOINT: dict[str, tuple[str, ...]] = {
    "C-LRSC-PAYLOAD": ("cp_args_cross",),
    "C-LRSC-VALID-IGNORED": ("cp_valid_pair",),
    "C-LRSC-CALL-ON": ("cp_call_withdraw_after_run",),
}

# Checkpoint -> coverage implementation and intended sampling entry.
CHECKPOINT_COVERAGE_TRACE: dict[str, dict[str, Any]] = {
    "C-LRSC-CALL-ON": {
        "groups": ("call_on",),
        "sampling_entry": "sample_edge",
        "scenarios": ("S-LRSC-CALL-ON", "S-LRSC-CALL-CONTINUOUS"),
        "sampling_phase": "clock rising edge with inputs stable; monitor RISING_STABLE snapshot",
        "valid_condition": "observed pins equal driven history and candidate enable=io_valid&~reset (DPI receipt unobservable, Q1)",
    },
    "C-LRSC-NO-CALL": {
        "groups": ("no_call",),
        "sampling_entry": "sample_edge",
        "scenarios": ("S-LRSC-NO-CALL",),
        "sampling_phase": "clock rising edge with paired control and suppressed edges",
        "valid_condition": "suppressed input classification (io_valid=0 / reset=1) on matched pins; DPI zero-call receipt unobservable (Q1)",
    },
    "C-LRSC-VALID-IGNORED": {
        "groups": ("valid_field",),
        "sampling_entry": "sample_edge",
        "scenarios": ("S-LRSC-VALID-IGNORED",),
        "sampling_phase": "clock rising edge with io_bits_valid=0 and 1 enabled edges",
        "valid_condition": "both valid values observed on enabled edges with identical raw args (Q3 inferred; no DPI receipt claim)",
    },
    "C-LRSC-PAYLOAD": {
        "groups": ("payload",),
        "sampling_entry": "sample_edge",
        "scenarios": ("S-LRSC-PAYLOAD",),
        "sampling_phase": "clock rising edge enabled snapshot with raw 8-bit coreid and 1-bit success pins",
        "valid_condition": "observed input pin success/coreid raw bits equal driven history incl. high-bit boundary (DPI arg receipt unobservable, Q1/Q2/Q5)",
    },
    "C-LRSC-RESET-GATE": {
        "groups": ("reset_gate",),
        "sampling_entry": "sample_edge",
        "scenarios": ("S-LRSC-RESET-GATE",),
        "sampling_phase": "clock rising edge across reset 0->1->0 control sequence",
        "valid_condition": "reset=1 edge suppressed and before/after control edges enabled on matched pins (Q4 inferred; no DPI receipt claim)",
    },
    "C-LRSC-MACRO-BRANCH": {
        "groups": ("macro_branch",),
        "sampling_entry": "sample_build_record",
        "scenarios": ("S-LRSC-MACRO-BRANCH",),
        "sampling_phase": "build/config record paired with whole-window call count",
        "valid_condition": "confirmed build macro branch outcome; deferred while Q1 open",
    },
    "C-LRSC-MACRO-CONFIG": {
        "groups": ("macro_config",),
        "sampling_entry": "sample_build_record",
        "scenarios": ("S-LRSC-MACRO-CONFIG",),
        "sampling_phase": "pre-build config and controlled header source record",
        "valid_condition": "confirmed target/non-target macro config and header source; deferred while Q1 open",
    },
}


# Coverage policy / goal semantics fixed before execution.
COVERAGE_POLICY: dict[str, Any] = {
    "formal_goal_percent": 100,
    "formal_group_goals": {
        "call_on": 100,
        "no_call": 100,
        "reset_gate": 100,
        "payload": 100,
        "valid_field": 100,
    },
    "deferred_group_goals": {
        "macro_branch": 100,
        "macro_config": 100,
    },
    "selftest_group_capture": False,
    "weight": "uniform default weights; no custom weight changes planned",
    "hit_threshold": "each active bin observed from a legal scenario on a checked monitor snapshot with independent comparison",
    "ignore_bins": (),
    "crosses": {
        "cp_args_cross": {
            "axes": ("io_success", "io_coreid_boundary"),
            "full_range": True,
            "bins": 10,
            "reason": "success x coreid boundary cross required by C-LRSC-PAYLOAD",
        }
    },
    "deferred_policy": (
        "macro_branch/macro_config definitions remain formal 100% targets but are deferred and not "
        "instantiated/sampled while Q1 (target macro config and controlled DifftestMacros.svh) is open; "
        "their observation gap is recorded in verification spec section 6/8 and stage evidence"
    ),
    "observation_boundary": (
        "Current build rtl_defines=[] does not compile the DIFFTEST DPI branch and the DUT has no output "
        "ports; active bins classify only observable input pins and the independently checked candidate "
        "enable rule on the monitor snapshot. No bin claims a DPI call receipt, argument receipt or zero-call "
        "observation (Q1/Q6 open)."
    ),
    "no_green_shortcuts": (
        "no bin deleted, no goal lowered, no ignore/exclusion added to obtain green"
    ),
    "sampling": (
        "derived transaction attributes sampled in env.exchange after EnvironmentChainChecker accepts the "
        "immutable monitor snapshot via sample_edge; no raw-pin Execution bind because DUT has no output "
        "ports and DPI call/time/args are not observable in this build"
    ),
}


# ---------------------------------------------------------------------------
# Cover group definitions (active observable-domain groups, goal 100)
# ---------------------------------------------------------------------------

CALL_ON_GROUP = CoverGroupDef(
    "lrscevent.call_on",
    (
        CoverPointDef(
            "cp_call_enable",
            {"call_enabled": Bin.values(1), "call_suppressed": Bin.values(0)},
            description=(
                "C-LRSC-CALL-ON R-LRSC-001 S-LRSC-CALL-ON "
                "S-LRSC-CALL-CONTINUOUS: observed candidate enable=io_valid&~reset "
                "at rising edge with pins matching driven history"
            ),
        ),
        CoverPointDef(
            "cp_call_time",
            {"single_enabled_edge_stable": Bin.values(1)},
            description=(
                "C-LRSC-CALL-ON R-LRSC-001 S-LRSC-CALL-ON: enabled rising edge "
                "captured at RISING_STABLE phase with clock=1 and matched pins "
                "(DPI call at edge unobservable in current build, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_args",
            {"input_args_match_driven": Bin.values(1)},
            description=(
                "C-LRSC-CALL-ON C-LRSC-PAYLOAD R-LRSC-004 S-LRSC-CALL-ON: "
                "observed io_bits_success and io_bits_coreid input pins match the "
                "driven edge history on an enabled edge (DPI arg receipt unobservable, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_call_consecutive",
            {"four_consecutive_enabled_edges": Bin.values(4)},
            description=(
                "C-LRSC-CALL-ON R-LRSC-001 S-LRSC-CALL-CONTINUOUS: four "
                "consecutive enabled rising edges observed with matched pins "
                "(DPI call count unobservable in current build, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_call_withdraw_after_run",
            {"disabled_after_run4": Bin.values(1)},
            description=(
                "C-LRSC-CALL-ON R-LRSC-001 S-LRSC-CALL-CONTINUOUS: disabled "
                "edge after four consecutive enabled edges observed with matched pins"
            ),
        ),
    ),
)

NO_CALL_GROUP = CoverGroupDef(
    "lrscevent.no_call",
    (
        CoverPointDef(
            "cp_gate_valid0",
            {"suppressed_on_valid0": Bin.values(1)},
            description=(
                "C-LRSC-NO-CALL R-LRSC-002 S-LRSC-NO-CALL: io_valid=0, "
                "reset=0 rising edge observed suppressed on matched pins "
                "(DPI zero-call receipt unobservable, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_gate_reset1",
            {"suppressed_on_reset1": Bin.values(1)},
            description=(
                "C-LRSC-NO-CALL C-LRSC-RESET-GATE R-LRSC-002 R-LRSC-005 "
                "S-LRSC-NO-CALL S-LRSC-RESET-GATE: reset=1, io_valid=1 rising edge "
                "observed suppressed on matched pins (DPI zero-call receipt unobservable, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_control_edge",
            {"control_enabled_edge": Bin.values(1)},
            description=(
                "C-LRSC-NO-CALL R-LRSC-002 S-LRSC-NO-CALL: paired enabled "
                "control edge observed with matched pins and candidate enable=1"
            ),
        ),
    ),
)

RESET_GATE_GROUP = CoverGroupDef(
    "lrscevent.reset_gate",
    (
        CoverPointDef(
            "cp_gate_reset1",
            {"suppressed_on_reset1": Bin.values(1)},
            description=(
                "C-LRSC-RESET-GATE R-LRSC-005 S-LRSC-RESET-GATE: reset=1 "
                "rising edge observed suppressed on matched pins (DPI receipt unobservable, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_reset_recovery",
            {"recovered_after_reset": Bin.values(1)},
            description=(
                "C-LRSC-RESET-GATE R-LRSC-005 S-LRSC-RESET-GATE: reset 0->1->0 "
                "sequence suppresses only the reset=1 edge and enables control edges on matched pins"
            ),
        ),
    ),
)

PAYLOAD_GROUP = CoverGroupDef(
    "lrscevent.payload",
    (
        CoverPointDef(
            "cp_args_success",
            {"success_0": Bin.values(0), "success_1": Bin.values(1)},
            description=(
                "C-LRSC-PAYLOAD R-LRSC-004 S-LRSC-PAYLOAD: observed 1-bit "
                "io_bits_success input pin raw value on an enabled edge (DPI receipt unobservable, Q1)"
            ),
        ),
        CoverPointDef(
            "cp_args_coreid_boundary",
            {
                "coreid_00": Bin.values(0x00),
                "coreid_01": Bin.values(0x01),
                "coreid_7f": Bin.values(0x7F),
                "coreid_80": Bin.values(0x80),
                "coreid_ff": Bin.values(0xFF),
            },
            description=(
                "C-LRSC-PAYLOAD R-LRSC-004 S-LRSC-PAYLOAD: observed 8-bit "
                "io_bits_coreid input pin raw value at boundary encodings"
            ),
        ),
        CoverPointDef(
            "cp_args_type_boundary",
            {"raw_uint8_0x80": Bin.values(0x80), "raw_uint8_0xff": Bin.values(0xFF)},
            description=(
                "C-LRSC-PAYLOAD R-LRSC-004 S-LRSC-PAYLOAD Q5: high-bit coreid "
                "observed on input pins as raw uint8_t without sign extension"
            ),
        ),
        CoverPointDef(
            "cp_args_cross",
            {
                "success0_coreid_00": Bin.values(0x000),
                "success0_coreid_01": Bin.values(0x001),
                "success0_coreid_7f": Bin.values(0x07F),
                "success0_coreid_80": Bin.values(0x080),
                "success0_coreid_ff": Bin.values(0x0FF),
                "success1_coreid_00": Bin.values(0x100),
                "success1_coreid_01": Bin.values(0x101),
                "success1_coreid_7f": Bin.values(0x17F),
                "success1_coreid_80": Bin.values(0x180),
                "success1_coreid_ff": Bin.values(0x1FF),
            },
            description=(
                "C-LRSC-PAYLOAD R-LRSC-004 S-LRSC-PAYLOAD: success x "
                "coreid-boundary cross encoded as (success<<8)|coreid on matched input pins"
            ),
        ),
        CoverPointDef(
            "cp_args",
            {"input_args_match_driven": Bin.values(1)},
            description=(
                "C-LRSC-PAYLOAD C-LRSC-CALL-ON R-LRSC-004 S-LRSC-PAYLOAD: "
                "observed input pin io_bits_success/io_bits_coreid match driven edge history"
            ),
        ),
    ),
)

VALID_FIELD_GROUP = CoverGroupDef(
    "lrscevent.valid_field",
    (
        CoverPointDef(
            "cp_valid_field0",
            {"valid0_enabled_edge": Bin.values(1)},
            description=(
                "C-LRSC-VALID-IGNORED R-LRSC-003 S-LRSC-VALID-IGNORED Q3: "
                "io_bits_valid=0 observed on an enabled edge with matched pins"
            ),
        ),
        CoverPointDef(
            "cp_valid_field1",
            {"valid1_enabled_edge": Bin.values(1)},
            description=(
                "C-LRSC-VALID-IGNORED R-LRSC-003 S-LRSC-VALID-IGNORED Q3: "
                "io_bits_valid=1 observed on an enabled edge with matched pins"
            ),
        ),
        CoverPointDef(
            "cp_valid_pair",
            {"same_args_both_valid_values": Bin.values(1)},
            description=(
                "C-LRSC-VALID-IGNORED R-LRSC-003 S-LRSC-VALID-IGNORED Q3: "
                "io_bits_valid=0 and 1 enabled edges observed consecutively with same raw args"
            ),
        ),
    ),
)

# Deferred group definitions: kept at formal goal 100 for future Q1 build
# confirmation, but not instantiated/registered while Q1 remains open.
MACRO_BRANCH_GROUP = CoverGroupDef(
    "lrscevent.macro_branch",
    (
        CoverPointDef(
            "cp_macro_branch",
            {
                "target_branch_called": Bin.values(1),
                "synthesis_branch_zero_calls": Bin.values(2),
                "no_difftest_branch_zero_calls": Bin.values(3),
                "fpga_branch_zero_calls": Bin.values(4),
            },
            description=(
                "C-LRSC-MACRO-BRANCH R-LRSC-006 S-LRSC-MACRO-BRANCH deferred Q1: "
                "build macro branch class paired with whole-window call count"
            ),
        ),
    ),
)

MACRO_CONFIG_GROUP = CoverGroupDef(
    "lrscevent.macro_config",
    (
        CoverPointDef(
            "cp_macro_config",
            {
                "target_config_confirmed": Bin.values(1),
                "non_target_config_confirmed": Bin.values(2),
            },
            description=(
                "C-LRSC-MACRO-CONFIG R-LRSC-007 S-LRSC-MACRO-CONFIG deferred Q1: "
                "confirmed target macro config and controlled DifftestMacros.svh source"
            ),
        ),
    ),
)

# Auxiliary local-consistency group: never registered with the managed capture
# sink, so its samples never enter the run functional coverage report.
SELFCHECK_GROUP = CoverGroupDef(
    "lrscevent.selfcheck",
    (
        CoverPointDef(
            "cp_selfcheck_matrix",
            {"behavior_outcome_matrix_consistent": Bin.values(1)},
            description=(
                "SELFTEST-CONSISTENCY: behavior class x outcome matrix, "
                "requirement and checkpoint trace consistency; no DUT credit"
            ),
        ),
        CoverPointDef(
            "cp_selfcheck_trace",
            {"coverage_trace_consistent": Bin.values(1)},
            description=(
                "SELFTEST-CONSISTENCY: planned coverpoints, scenario tags and "
                "sampling interface linkage; no DUT functional coverage credit"
            ),
        ),
    ),
)

# Active (captured in the current observable-domain build) formal groups.
FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "call_on": CALL_ON_GROUP,
    "no_call": NO_CALL_GROUP,
    "reset_gate": RESET_GATE_GROUP,
    "payload": PAYLOAD_GROUP,
    "valid_field": VALID_FIELD_GROUP,
}

DEFERRED_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "macro_branch": MACRO_BRANCH_GROUP,
    "macro_config": MACRO_CONFIG_GROUP,
}

ALL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    **FORMAL_GROUP_DEFS,
    **DEFERRED_GROUP_DEFS,
}

GROUP_NAMES: dict[str, str] = {
    "call_on": "lrscevent.call_on",
    "no_call": "lrscevent.no_call",
    "reset_gate": "lrscevent.reset_gate",
    "payload": "lrscevent.payload",
    "valid_field": "lrscevent.valid_field",
    "macro_branch": "lrscevent.macro_branch",
    "macro_config": "lrscevent.macro_config",
    "selfcheck": "lrscevent.selfcheck",
}


# ---------------------------------------------------------------------------
# Sampling interface for the environment monitor (transaction snapshot path)
# ---------------------------------------------------------------------------

_REQUIRED_SNAPSHOT_FIELDS = (
    "io_valid",
    "reset",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
    "expected_enable",
    "phase_ok",
    "pins_match",
)

_EDGE_OPTIONAL_FIELDS = (
    "consecutive_run_len",
    "withdrawn_after_run4",
    "reset_recovery_clean",
    "valid_pair_same_args",
)


def _field(snapshot: Any, name: str, default: Any = None) -> Any:
    if isinstance(snapshot, Mapping):
        return snapshot.get(name, default)
    return getattr(snapshot, name, default)


def make_edge_snapshot(
    observation: Any,
    *,
    expected_enable: int,
    phase_ok: bool,
    pins_match: bool,
    consecutive_run_len: int = 0,
    withdrawn_after_run4: bool = False,
    reset_recovery_clean: bool = False,
    valid_pair_same_args: bool = False,
) -> dict[str, Any]:
    """Build the immutable sampling snapshot from a checked monitor observation.

    observed input fields come from the monitor's rising-edge pin capture;
    expected_enable is derived independently from the driven input history;
    phase_ok/pins_match record EnvironmentChainChecker acceptance of this edge.
    No DPI-call field is present because the current build cannot observe it.
    """

    return {
        "io_valid": int(observation.io_valid),
        "reset": int(observation.reset),
        "io_bits_valid": int(observation.io_bits_valid),
        "io_bits_success": int(observation.io_bits_success),
        "io_bits_coreid": int(observation.io_bits_coreid),
        "expected_enable": int(expected_enable),
        "phase_ok": bool(phase_ok),
        "pins_match": bool(pins_match),
        "edge_time": int(observation.tick),
        "consecutive_run_len": int(consecutive_run_len),
        "withdrawn_after_run4": bool(withdrawn_after_run4),
        "reset_recovery_clean": bool(reset_recovery_clean),
        "valid_pair_same_args": bool(valid_pair_same_args),
    }


def instantiate_coverage_groups(
    namespace: str = "lrscevent",
    *,
    include_selftest: bool = False,
    include_deferred: bool = False,
) -> dict[str, Any]:
    """Instantiate one handle per active formal group (plus optional groups).

    The environment calls register_capture() on the returned formal groups and
    samples them on the checked monitor snapshot. Group names stay stable so
    RunToffee functional coverage JSON can be reconciled against this module.
    Deferred macro groups are not instantiated by default while Q1 is open.
    """


    definitions = dict(FORMAL_GROUP_DEFS)
    if include_deferred:
        definitions.update(DEFERRED_GROUP_DEFS)
    prefix = "" if namespace in ("", "lrscevent") else f"{namespace}."
    groups = {
        key: definition.instantiate(f"{prefix}{GROUP_NAMES[key]}")
        for key, definition in definitions.items()
    }
    if include_selftest:
        groups["selfcheck"] = SELFCHECK_GROUP.instantiate(
            f"{prefix}{GROUP_NAMES['selfcheck']}"
        )
    return groups


def _sample(group: Any, values: Mapping[str, Any]) -> Any:
    """Call a Toffee CoverGroup sample method with a coverpoint->value mapping."""

    return group.sample(dict(values))


def _enabled_ok(snapshot: Any) -> bool:
    return (
        int(_field(snapshot, "expected_enable")) == 1
        and bool(_field(snapshot, "phase_ok"))
        and bool(_field(snapshot, "pins_match"))
    )


def _suppressed_ok(snapshot: Any) -> bool:
    return (
        int(_field(snapshot, "expected_enable")) == 0
        and bool(_field(snapshot, "phase_ok"))
        and bool(_field(snapshot, "pins_match"))
    )


def derive_edge_classification(snapshot: Any) -> dict[str, Any]:
    """Derive observable-domain coverage classification from one edge snapshot.

    Classification uses only observed input pins, the independent expected
    enable value and checker acceptance flags; it never reads DUT internals and
    never claims an unobserved DPI call receipt.
    """

    io_valid = int(_field(snapshot, "io_valid"))
    reset = int(_field(snapshot, "reset"))
    bits_valid = int(_field(snapshot, "io_bits_valid"))
    success = int(_field(snapshot, "io_bits_success"))
    coreid = int(_field(snapshot, "io_bits_coreid"))
    expected_enable = int(_field(snapshot, "expected_enable"))

    enabled_ok = _enabled_ok(snapshot)
    suppressed_ok = _suppressed_ok(snapshot)
    classified_enable = io_valid & (1 - reset)
    run_len = int(_field(snapshot, "consecutive_run_len", 0) or 0)
    run_bin = 4 if run_len >= 4 else 0

    return {
        "classified_enable": classified_enable,
        "enable_agrees_with_expected": int(classified_enable == expected_enable),
        "enabled_ok": int(enabled_ok),
        "suppressed_ok": int(suppressed_ok),
        "single_enabled_edge_stable": int(enabled_ok),
        "input_args_match_driven": int(enabled_ok),
        "run_len_bin": run_bin,
        "withdrawn_after_run4": 1 if _field(snapshot, "withdrawn_after_run4", False) else 0,
        "reset_recovery_clean": 1 if _field(snapshot, "reset_recovery_clean", False) else 0,
        "valid_pair_same_args": 1 if _field(snapshot, "valid_pair_same_args", False) else 0,
        "valid0_edge_clean": int(suppressed_ok and io_valid == 0 and reset == 0),
        "reset1_edge_clean": int(suppressed_ok and reset == 1 and io_valid == 1),
        "control_edge_clean": int(enabled_ok and io_valid == 1 and reset == 0),
        "valid0_enabled": int(enabled_ok and bits_valid == 0),
        "valid1_enabled": int(enabled_ok and bits_valid == 1),
        "observed_success": success if enabled_ok else None,
        "observed_coreid": coreid if enabled_ok else None,
        "observed_enable": classified_enable,
        "expected_enable": expected_enable,
    }


def sample_edge(groups: Mapping[str, Any], snapshot: Any) -> dict[str, dict[str, Any]]:
    """Sample all rising-edge functional groups from one checked monitor snapshot.

    Required snapshot fields are listed in _REQUIRED_SNAPSHOT_FIELDS. The
    environment calls this exactly once per accepted rising edge after
    EnvironmentChainChecker validates the independent pin-chain comparison.
    """

    missing = [name for name in _REQUIRED_SNAPSHOT_FIELDS if _field(snapshot, name) is None]
    if missing:
        raise ValueError(f"edge coverage snapshot misses fields: {missing}")

    c = derive_edge_classification(snapshot)
    sampled: dict[str, dict[str, Any]] = {}

    if "call_on" in groups:
        values = {
            "cp_call_enable": int(c["classified_enable"] if c["enable_agrees_with_expected"] else 0),
            "cp_call_time": c["single_enabled_edge_stable"],
            "cp_args": c["input_args_match_driven"],
            "cp_call_consecutive": c["run_len_bin"],
            "cp_call_withdraw_after_run": c["withdrawn_after_run4"],
        }
        _sample(groups["call_on"], values)
        sampled["call_on"] = values

    if "no_call" in groups:
        values = {
            "cp_gate_valid0": c["valid0_edge_clean"],
            "cp_gate_reset1": c["reset1_edge_clean"],
            "cp_control_edge": c["control_edge_clean"],
        }
        _sample(groups["no_call"], values)
        sampled["no_call"] = values

    if "reset_gate" in groups:
        values = {
            "cp_gate_reset1": c["reset1_edge_clean"],
            "cp_reset_recovery": c["reset_recovery_clean"],
        }
        _sample(groups["reset_gate"], values)
        sampled["reset_gate"] = values

    if "payload" in groups and c["enabled_ok"]:
        raw_success = int(c["observed_success"]) & 0x1
        raw_coreid = int(c["observed_coreid"]) & 0xFF
        values = {
            "cp_args_success": raw_success,
            "cp_args_coreid_boundary": raw_coreid,
            "cp_args_type_boundary": raw_coreid,
            "cp_args_cross": (raw_success << 8) | raw_coreid,
            "cp_args": c["input_args_match_driven"],
        }
        _sample(groups["payload"], values)
        sampled["payload"] = values

    if "valid_field" in groups and c["expected_enable"] == 1:
        values = {
            "cp_valid_field0": c["valid0_enabled"],
            "cp_valid_field1": c["valid1_enabled"],
            "cp_valid_pair": c["valid_pair_same_args"],
        }
        _sample(groups["valid_field"], values)
        sampled["valid_field"] = values

    return sampled


def sample_build_record(
    groups: Mapping[str, Any],
    *,
    branch_outcome: int | None = None,
    config_status: int | None = None,
) -> dict[str, dict[str, Any]]:
    """Sample deferred macro/config groups only from explicit build/config evidence.

    branch_outcome: 1=target branch called, 2=SYNTHESIS branch zero calls,
                    3=no-DIFFTEST branch zero calls, 4=CONFIG_DIFFTEST_FPGA
                    branch zero calls.
    config_status:  1=target config confirmed with controlled header source,
                    2=non-target config confirmed.
    Callers must supply values backed by real build receipts/config records;
    the current rtl_defines=[] build and the UT include-closure stub are not
    enough to close Q1, so this function is not called automatically.
    """

    sampled: dict[str, dict[str, Any]] = {}
    if branch_outcome is not None:
        if branch_outcome not in (1, 2, 3, 4):
            raise ValueError(f"invalid macro branch outcome: {branch_outcome}")
        if "macro_branch" not in groups:
            raise KeyError("macro_branch group is not instantiated")
        values = {"cp_macro_branch": branch_outcome}
        _sample(groups["macro_branch"], values)
        sampled["macro_branch"] = values
    if config_status is not None:
        if config_status not in (1, 2):
            raise ValueError(f"invalid macro config status: {config_status}")
        if "macro_config" not in groups:
            raise KeyError("macro_config group is not instantiated")
        values = {"cp_macro_config": config_status}
        _sample(groups["macro_config"], values)
        sampled["macro_config"] = values
    return sampled


def sample_selfcheck(
    groups: Mapping[str, Any], *, matrix_consistent: bool, trace_consistent: bool
) -> dict[str, int]:
    """Sample the auxiliary local-consistency group (never registered/captured)."""

    if "selfcheck" not in groups:
        raise KeyError("selfcheck group is not instantiated")
    values = {
        "cp_selfcheck_matrix": int(bool(matrix_consistent)),
        "cp_selfcheck_trace": int(bool(trace_consistent)),
    }
    _sample(groups["selfcheck"], values)
    return values


# ---------------------------------------------------------------------------
# Executable consistency self-check (accounting only; not DUT verification)
# ---------------------------------------------------------------------------

def consistency_report(source_path: str | Path | None = None) -> dict[str, Any]:
    """Check coverage trace tables against this module's source text.

    Passing this report only proves the local accounting is consistent; it
    does not prove oracle independence, actual sampling execution or DUT
    correctness.
    """

    path = Path(source_path) if source_path is not None else Path(__file__)
    text = path.read_text(encoding="utf-8")
    failures: list[str] = []

    defined_points = set(re.findall(r'CoverPointDef\(\s*"([^"]+)"', text))
    planned_points = {
        point
        for points in PLANNED_COVERPOINTS_BY_CHECKPOINT.values()
        for point in points
    }
    extra_points = {
        point
        for points in EXTRA_COVERPOINTS_BY_CHECKPOINT.values()
        for point in points
    }
    missing_points = sorted((planned_points | extra_points) - defined_points)

    description_strings = re.findall(r'description=\(([^)]*?)\)', text, flags=re.DOTALL)
    description_text = "\n".join(description_strings)
    missing_checkpoint_descriptions = [
        checkpoint for checkpoint in CHECKPOINTS if checkpoint not in description_text
    ]

    behavior_requirements = {
        requirement
        for requirements in BEHAVIOR_GROUP_REQUIREMENTS.values()
        for requirement in requirements
    }
    missing_requirements = sorted(set(ALL_REQUIREMENTS) - behavior_requirements)

    checkpoint_set = set(CHECKPOINTS)
    mapped_checkpoints = {
        cp
        for cps in REQUIREMENT_CHECKPOINTS.values()
        for cp in cps
    } | {
        cp
        for cps in SCENARIO_CHECKPOINTS.values()
        for cp in cps
    }
    unknown_mapped_checkpoints = sorted(mapped_checkpoints - checkpoint_set)
    missing_checkpoints = sorted(checkpoint_set - mapped_checkpoints)

    declared_scenarios = set(ACTIVE_SCENARIOS) | set(DEFERRED_SCENARIOS) | set(
        OUT_OF_DOMAIN_SCENARIOS
    )
    unknown_mapped_scenarios = sorted(set(SCENARIO_CHECKPOINTS) - declared_scenarios)
    missing_mapped_scenarios = sorted(
        (set(ACTIVE_SCENARIOS) | set(DEFERRED_SCENARIOS)) - set(SCENARIO_CHECKPOINTS)
    )

    trace_missing_checkpoints = [
        checkpoint for checkpoint in CHECKPOINTS if checkpoint not in CHECKPOINT_COVERAGE_TRACE
    ]
    trace_bad_sampling: list[str] = []
    trace_bad_groups: list[str] = []
    for checkpoint, trace in CHECKPOINT_COVERAGE_TRACE.items():
        sampling_entry = trace.get("sampling_entry")
        if not isinstance(sampling_entry, str) or f"def {sampling_entry}(" not in text:
            trace_bad_sampling.append(f"{checkpoint}:{sampling_entry}")
        for group_key in trace.get("groups", ()):
            if group_key not in ALL_GROUP_DEFS or group_key not in GROUP_NAMES:
                trace_bad_groups.append(f"{checkpoint}:{group_key}")
            elif GROUP_NAMES[group_key] not in text:
                trace_bad_groups.append(f"{checkpoint}:{group_key}:name")

    if missing_points:
        failures.append(f"planned/extra coverpoints missing from CoverPointDef: {missing_points}")
    if missing_checkpoint_descriptions:
        failures.append(
            "checkpoint IDs missing from CoverPointDef description strings: "
            f"{missing_checkpoint_descriptions}"
        )
    if missing_requirements:
        failures.append(f"requirements missing from behavior mapping: {missing_requirements}")
    if unknown_mapped_checkpoints:
        failures.append(f"unknown checkpoints in mappings: {unknown_mapped_checkpoints}")
    if missing_checkpoints:
        failures.append(f"checkpoints not mapped to requirements/scenarios: {missing_checkpoints}")
    if unknown_mapped_scenarios:
        failures.append(f"unknown scenarios in SCENARIO_CHECKPOINTS: {unknown_mapped_scenarios}")
    if missing_mapped_scenarios:
        failures.append(
            f"active/deferred scenarios lacking checkpoint mapping: {missing_mapped_scenarios}"
        )
    if trace_missing_checkpoints:
        failures.append(
            f"checkpoints lacking coverage/sampling trace: {trace_missing_checkpoints}"
        )
    if trace_bad_sampling:
        failures.append(
            f"checkpoint sampling entries missing from module: {trace_bad_sampling}"
        )
    if trace_bad_groups:
        failures.append(
            f"checkpoint coverage group references invalid: {trace_bad_groups}"
        )
    policy_groups = set(COVERAGE_POLICY.get("formal_group_goals", {})) | set(
        COVERAGE_POLICY.get("deferred_group_goals", {})
    )
    if policy_groups != set(ALL_GROUP_DEFS):
        failures.append(
            f"coverage policy group set differs from definitions: {sorted(policy_groups)}"
        )
    if COVERAGE_POLICY.get("ignore_bins"):
        failures.append("ignore_bins must remain empty; no bin accepted as ignored")
    for key, goal in COVERAGE_POLICY.get("formal_group_goals", {}).items():
        if goal != 100:
            failures.append(f"formal group {key} goal changed from task policy 100: {goal}")
    for key, goal in COVERAGE_POLICY.get("deferred_group_goals", {}).items():
        if goal != 100:
            failures.append(f"deferred group {key} goal changed from task policy 100: {goal}")

    return {
        "ok": not failures,
        "failures": failures,
        "defined_coverpoints": sorted(defined_points),
        "planned_coverpoints": sorted(planned_points),
        "extra_coverpoints": sorted(extra_points),
        "checkpoints": list(CHECKPOINTS),
        "active_scenarios": list(ACTIVE_SCENARIOS),
        "deferred_scenarios": list(DEFERRED_SCENARIOS),
        "out_of_domain_scenarios": dict(OUT_OF_DOMAIN_SCENARIOS),
        "note": "Accounting consistency only; not DUT functional coverage or correctness proof.",
    }
