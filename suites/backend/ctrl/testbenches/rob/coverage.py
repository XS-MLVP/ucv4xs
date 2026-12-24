"""Functional coverage definitions and port bindings for the Rob DUT.

The module defines coverage groups by behavior family, binds only exported
``io_*``/``reset`` ports, and records checkpoint/scenario traceability. It does
not execute scenarios or claim functional pass; the environment stage assembles
the sampling paths and the test stage runs real comparisons.
"""

from dataclasses import dataclass
from typing import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Execution, RisingEdge


CHECKPOINT_IDS = (
    "C-ENQ-ACCEPT",
    "C-ENQ-ALLOC",
    "C-ENQ-SNAPSHOT",
    "C-COMMIT-ORDER",
    "C-COMMIT-GATING",
    "C-EMPTY",
    "C-REDIRECT",
    "C-FLUSH",
    "C-EXCEPTION-RESULT",
    "C-RESET-STATE",
    "C-RESET-OUTPUT",
    "C-DIFFTEST",
    "C-OBS-EXPORT",
)

ACTIVE_SCENARIOS = (
    "ENQ-ACCEPT-SINGLE",
    "ENQ-ACCEPT-MULTI",
    "ENQ-BACKPRESSURE-FULL",
    "ENQ-BACKPRESSURE-BLOCK",
    "ENQ-THRESHOLD-SPLIT",
    "ENQ-ALLOC-FIRSTUOP",
    "ENQ-ALLOC-WRAP160",
    "ENQ-SNAPSHOT-WRITE",
    "ENQ-SNAPSHOT-RELEASE",
    "ENQ-SNAPSHOT-REDIRECT-SUPPRESS",
    "COMMIT-SINGLE",
    "COMMIT-BURST-8",
    "COMMIT-ONLY-ONE",
    "COMMIT-NO-REPEAT",
    "COMMIT-EMPTY",
    "COMMIT-GATE-REDIRECT",
    "COMMIT-GATE-FLUSH",
    "COMMIT-GATE-WFI",
    "COMMIT-GATE-ERROR",
    "COMMIT-GATE-TRACE",
    "EMPTY-AFTER-RESET",
    "EMPTY-LAST-COMMIT",
    "EMPTY-VALID-GATE",
    "REDIRECT-KILL-YOUNGER",
    "REDIRECT-RECOVERY-ORDER",
    "REDIRECT-SAME-CYCLE-PRIORITY",
    "FLUSH-EXCEPTION",
    "FLUSH-PIPE-REPLAY",
    "FLUSH-LASTCYCLE-SUPPRESS",
    "EXCEPTION-RESULT-PHASE",
    "EXCEPTION-NO-EVENT",
    "RESET-STATE-INFLIGHT",
)

DEFERRED_SCENARIOS = (
    "FLUSH-WBNEEDFLUSH-MAP",
    "FLUSH-INTERRUPT-PRIORITY",
    "RESET-OUTPUT-SHIELD",
    "DIFFTEST-REPORT",
    "DIFFTRAP-COMMIT-INDICATOR",
    "OBS-EXPORT-AUDIT",
)

OUT_OF_DOMAIN_SCENARIOS = (
    "OOD-UPSTREAM-ENQ",
    "OOD-RENAME-MAPPING",
    "OOD-EXECUTION",
    "OOD-MEMORY-DATA",
    "OOD-BRANCH-PREDICTION",
    "OOD-BUS-FAULT",
    "OOD-RESET-SHIELD",
    "OOD-DIFFTEST-ENV",
    "OOD-OBS-CONSUMER",
)


@dataclass(frozen=True)
class CoverItem:
    instance: str
    checkpoints: tuple[str, ...]
    scenarios: tuple[str, ...]
    definition: CoverGroupDef
    point_names: tuple[str, ...]
    point_sources: Mapping[str, str]
    capture: bool = True


def _binary() -> dict:
    return {"low": Bin.values(0), "high": Bin.values(1)}


def _rob_idx_bins() -> dict:
    return {"rob_range": Bin.ranges((0, 159)), "wrap_region": Bin.ranges((160, 255))}


def _ftq_bins() -> dict:
    return {"ftq_range": Bin.ranges((0, 63))}


def _lane_specs(prefix: str, source_format: str, count: int = 8) -> list[tuple[str, dict, str]]:
    return [
        (f"{prefix}_{index}", _binary(), source_format.format(index))
        for index in range(count)
    ]


def _group(
    instance: str,
    checkpoints: tuple[str, ...],
    scenarios: tuple[str, ...],
    specs: list[tuple[str, dict, str]],
    capture: bool = True,
    crosses: tuple[CrossDef, ...] = (),
) -> CoverItem:
    point_names = tuple(name for name, _, _ in specs)
    if len(set(point_names)) != len(point_names):
        raise ValueError(f"duplicate coverage point in {instance}")
    for cross in crosses:
        if not set(cross.points).issubset(point_names):
            raise ValueError(f"cross {cross.name} references unknown point in {instance}")
    description = f"checkpoints: {', '.join(checkpoints)}; scenarios: {', '.join(scenarios)}"
    points = tuple(
        CoverPointDef(
            name,
            bins,
            source=source,
            description=f"checkpoints: {', '.join(checkpoints)}; scenarios: {', '.join(scenarios)}",
        )
        for name, bins, source in specs
    )
    definition = CoverGroupDef(
        instance.replace(".", "_"), points, crosses=crosses, description=description
    )
    point_sources = {name: source for name, _, source in specs}
    return CoverItem(
        instance=instance,
        checkpoints=checkpoints,
        scenarios=scenarios,
        definition=definition,
        point_names=point_names,
        point_sources=point_sources,
        capture=capture,
    )


_ENQ_ACCEPT_SPECS = [
    ("can_accept", {"accept": Bin.values(1), "backpressure": Bin.values(0)}, "in_enq_canAccept"),
    (
        "can_accept_for_dispatch",
        {"dispatch": Bin.values(1), "no_dispatch": Bin.values(0)},
        "in_enq_canAcceptForDispatch",
    ),
    *_lane_specs("req_valid", "in_enq_req_{}_valid"),
    *_lane_specs("block_backward", "in_enq_req_{}_bits_blockBackward"),
    ("redirect_valid", _binary(), "in_redirect_valid"),
    ("vec_excp_busy", _binary(), "in_fromVecExcpMod_busy"),
]

_ENQ_ALLOC_SPECS = [
    *_lane_specs("first_uop", "in_enq_req_{}_bits_firstUop"),
    *_lane_specs("snapshot", "in_enq_req_{}_bits_snapshot"),
    ("snpt_deq", _binary(), "in_snpt_snptDeq"),
    ("snpt_use", _binary(), "in_snpt_useSnpt"),
    (
        "snpt_select",
        {
            "slot0": Bin.values(0),
            "slot1": Bin.values(1),
            "slot2": Bin.values(2),
            "slot3": Bin.values(3),
        },
        "in_snpt_snptSelect",
    ),
    *_lane_specs("snpt_flush_vec", "in_snpt_flushVec_{}", count=4),
    ("rob_deq_ptr_flag", _binary(), "out_robDeqPtr_flag"),
    ("rob_deq_ptr_value", _rob_idx_bins(), "out_robDeqPtr_value"),
    ("redirect_valid", _binary(), "in_redirect_valid"),
]

_COMMIT_SPECS = [
    ("is_commit", {"no": Bin.values(0), "yes": Bin.values(1)}, "out_commits_isCommit"),
    *_lane_specs("commit_valid", "out_commits_commitValid_{}"),
    ("rob_idx_0_flag", _binary(), "out_commits_robIdx_0_flag"),
    ("rob_idx_0_value", _rob_idx_bins(), "out_commits_robIdx_0_value"),
    ("rob_idx_7_flag", _binary(), "out_commits_robIdx_7_flag"),
    ("rob_idx_7_value", _rob_idx_bins(), "out_commits_robIdx_7_value"),
    ("ftq_idx_0_flag", _binary(), "out_commits_info_0_ftqIdx_flag"),
    ("ftq_idx_0_value", _ftq_bins(), "out_commits_info_0_ftqIdx_value"),
    ("ftq_idx_7_flag", _binary(), "out_commits_info_7_ftqIdx_flag"),
    ("ftq_idx_7_value", _ftq_bins(), "out_commits_info_7_ftqIdx_value"),
    ("rab_is_commit", _binary(), "out_rabCommits_isCommit"),
    *_lane_specs("rab_commit_valid", "out_rabCommits_commitValid_{}"),
    *_lane_specs("rab_walk_valid", "out_rabCommits_walkValid_{}"),
    ("rab_is_walk", _binary(), "out_rabCommits_isWalk"),
    ("vl_is_commit", _binary(), "out_vlCommits_isCommit"),
    *_lane_specs("vl_commit_valid", "out_vlCommits_commitValid_{}"),
    *_lane_specs("vl_walk_valid", "out_vlCommits_walkValid_{}"),
    ("vl_is_walk", _binary(), "out_vlCommits_isWalk"),
    ("diff_rat_valid", _binary(), "out_diffRatCommitRobIdx_valid"),
    ("diff_rat_rob_idx_value", _rob_idx_bins(), "out_diffRatCommitRobIdx_bits_value"),
    *_lane_specs("diff_rat_vec_valid", "out_diffRatCommitRobIdxVec_{}_valid"),
    ("redirect_valid", _binary(), "in_redirect_valid"),
    ("flush_out_valid", _binary(), "out_flushOut_valid"),
    ("critical_error", _binary(), "in_csr_criticalErrorState"),
    ("trace_block", _binary(), "out_trace_blockCommit"),
    ("wfi_safe_mem", _binary(), "out_wfi_safeFromMem"),
    ("wfi_safe_frontend", _binary(), "out_wfi_safeFromFrontend"),
    ("wfi_enable", _binary(), "in_wfiEnable"),
]

_EMPTY_SPECS = [
    ("is_empty", {"empty": Bin.values(1), "nonempty": Bin.values(0)}, "in_enq_isEmpty"),
    *_lane_specs("req_valid", "in_enq_req_{}_valid"),
    ("rob_deq_ptr_flag", _binary(), "out_robDeqPtr_flag"),
    ("rob_deq_ptr_value", _rob_idx_bins(), "out_robDeqPtr_value"),
    ("reset", _binary(), "reset"),
]

_EXPORTED_EXCEPTION_VEC = (
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    15,
    19,
    20,
    21,
    22,
    23,
)

_RECOVERY_SPECS = [
    ("redirect_valid", _binary(), "in_redirect_valid"),
    ("redirect_level", _binary(), "in_redirect_bits_level"),
    ("redirect_rob_idx_flag", _binary(), "in_redirect_bits_robIdx_flag"),
    ("redirect_rob_idx_value", _rob_idx_bins(), "in_redirect_bits_robIdx_value"),
    ("redirect_rob_idx_is_former", _binary(), "in_redirect_bits_robIdx_isFormer"),
    ("redirect_is_mispred", _binary(), "in_redirect_bits_isMisPred"),
    ("flush_out_valid", _binary(), "out_flushOut_valid"),
    ("flush_ftq_idx_flag", _binary(), "out_flushOut_bits_ftqIdx_flag"),
    ("flush_ftq_idx_value", _ftq_bins(), "out_flushOut_bits_ftqIdx_value"),
    ("flush_ftq_offset", {"offset_range": Bin.ranges((0, 31))}, "out_flushOut_bits_ftqOffset"),
    ("flush_is_rvc", _binary(), "out_flushOut_bits_isRVC"),
    ("flush_level", _binary(), "out_flushOut_bits_level"),
    ("flush_rob_idx_flag", _binary(), "out_flushOut_bits_robIdx_flag"),
    ("flush_rob_idx_value", _rob_idx_bins(), "out_flushOut_bits_robIdx_value"),
    ("flush_rob_idx_is_former", _binary(), "out_flushOut_bits_robIdx_isFormer"),
    ("flush_interrupt", _binary(), "out_flushOut_bits_interrupt"),
    ("flush_satp", _binary(), "out_flushOut_bits_satpFlush"),
    ("flush_pc_former_len", {"former_len": Bin.ranges((0, 63))}, "out_flushPcInfo_formerLen"),
    ("flush_pc_is_rvc", _binary(), "out_flushPcInfo_flushIsRVC"),
    ("exception_valid", _binary(), "out_exception_valid"),
    *[
        (f"exception_vec_{bit}", _binary(), f"out_exception_bits_exceptionVec_{bit}")
        for bit in _EXPORTED_EXCEPTION_VEC
    ],
    (
        "exception_gpaddr",
        {
            "low56": Bin.ranges((0, (1 << 56) - 1)),
            "high8": Bin.ranges((1 << 56, (1 << 64) - 1)),
        },
        "out_exception_bits_gpaddr",
    ),
    ("exception_trigger", {"zero": Bin.values(0), "nonzero": Bin.ranges((1, 15))}, "out_exception_bits_trigger"),
    ("exception_is_interrupt", _binary(), "out_exception_bits_interruptState_interruptVec_valid"),
    ("exception_is_former", _binary(), "out_exception_bits_isFormer"),
    ("rab_is_walk", _binary(), "out_rabCommits_isWalk"),
    *_lane_specs("rab_walk_valid", "out_rabCommits_walkValid_{}"),
    ("vl_is_walk", _binary(), "out_vlCommits_isWalk"),
    *_lane_specs("vl_walk_valid", "out_vlCommits_walkValid_{}"),
    ("reset", _binary(), "reset"),
    ("rob_deq_ptr_flag", _binary(), "out_robDeqPtr_flag"),
    ("rob_deq_ptr_value", _rob_idx_bins(), "out_robDeqPtr_value"),
]

_ENQ_ACCEPT_CROSSES = (
    CrossDef(
        "accept_dispatch_threshold",
        ("can_accept", "can_accept_for_dispatch"),
        include=(
            ("accept", "dispatch"),
            ("accept", "no_dispatch"),
            ("backpressure", "no_dispatch"),
        ),
        description="C-ENQ-ACCEPT; ENQ-THRESHOLD-SPLIT; normal accept, dispatch-threshold split and full backpressure",
    ),
)

_COMMIT_CROSSES = (
    CrossDef(
        "commit_redirect_gate",
        ("is_commit", "redirect_valid"),
        include=(("yes", "low"), ("no", "high")),
        description="C-COMMIT-GATING; COMMIT-GATE-REDIRECT; commit allowed versus redirect suppression",
    ),
    CrossDef(
        "commit_flush_gate",
        ("is_commit", "flush_out_valid"),
        include=(("yes", "low"), ("no", "high")),
        description="C-COMMIT-GATING; COMMIT-GATE-FLUSH; commit allowed versus flush suppression",
    ),
    CrossDef(
        "commit_error_gate",
        ("is_commit", "critical_error"),
        include=(("yes", "low"), ("no", "high")),
        description="C-COMMIT-GATING; COMMIT-GATE-ERROR; commit allowed versus critical-error suppression",
    ),
    CrossDef(
        "commit_trace_gate",
        ("is_commit", "trace_block"),
        include=(("yes", "low"), ("no", "high")),
        description="C-COMMIT-GATING; COMMIT-GATE-TRACE; commit allowed versus trace suppression",
    ),
)

_SELFCHECK_SPECS = [
    ("can_accept", _binary(), "in_enq_canAccept"),
    ("is_commit", _binary(), "out_commits_isCommit"),
    ("is_empty", _binary(), "in_enq_isEmpty"),
    ("flush_out_valid", _binary(), "out_flushOut_valid"),
    ("exception_valid", _binary(), "out_exception_valid"),
    ("reset", _binary(), "reset"),
]


ENQ_ACCEPT = _group(
    "rob.enq.accept",
    ("C-ENQ-ACCEPT",),
    (
        "ENQ-ACCEPT-SINGLE",
        "ENQ-ACCEPT-MULTI",
        "ENQ-BACKPRESSURE-FULL",
        "ENQ-BACKPRESSURE-BLOCK",
        "ENQ-THRESHOLD-SPLIT",
    ),
    _ENQ_ACCEPT_SPECS,
    crosses=_ENQ_ACCEPT_CROSSES,
)

ENQ_ALLOC = _group(
    "rob.enq.alloc",
    ("C-ENQ-ALLOC", "C-ENQ-SNAPSHOT"),
    (
        "ENQ-ALLOC-FIRSTUOP",
        "ENQ-ALLOC-WRAP160",
        "ENQ-SNAPSHOT-WRITE",
        "ENQ-SNAPSHOT-RELEASE",
        "ENQ-SNAPSHOT-REDIRECT-SUPPRESS",
    ),
    _ENQ_ALLOC_SPECS,
)

COMMIT = _group(
    "rob.commit",
    ("C-COMMIT-ORDER", "C-COMMIT-GATING"),
    (
        "COMMIT-SINGLE",
        "COMMIT-BURST-8",
        "COMMIT-ONLY-ONE",
        "COMMIT-NO-REPEAT",
        "COMMIT-EMPTY",
        "COMMIT-GATE-REDIRECT",
        "COMMIT-GATE-FLUSH",
        "COMMIT-GATE-WFI",
        "COMMIT-GATE-ERROR",
        "COMMIT-GATE-TRACE",
    ),
    _COMMIT_SPECS,
    crosses=_COMMIT_CROSSES,
)

EMPTY = _group(
    "rob.status.empty",
    ("C-EMPTY",),
    ("EMPTY-AFTER-RESET", "EMPTY-LAST-COMMIT", "EMPTY-VALID-GATE"),
    _EMPTY_SPECS,
)

RECOVERY = _group(
    "rob.recovery",
    ("C-REDIRECT", "C-FLUSH", "C-EXCEPTION-RESULT", "C-RESET-STATE"),
    (
        "REDIRECT-KILL-YOUNGER",
        "REDIRECT-RECOVERY-ORDER",
        "REDIRECT-SAME-CYCLE-PRIORITY",
        "FLUSH-EXCEPTION",
        "FLUSH-PIPE-REPLAY",
        "FLUSH-LASTCYCLE-SUPPRESS",
        "EXCEPTION-RESULT-PHASE",
        "EXCEPTION-NO-EVENT",
        "RESET-STATE-INFLIGHT",
    ),
    _RECOVERY_SPECS,
)

SELFCHECK = _group(
    "rob.selfcheck.signals",
    ("SELFTEST",),
    ("SELFTEST-COVERAGE-MODEL",),
    _SELFCHECK_SPECS,
    capture=False,
)

FORMAL_ITEMS = (ENQ_ACCEPT, ENQ_ALLOC, COMMIT, EMPTY, RECOVERY)
SELFCHECK_ITEMS = (SELFCHECK,)


CHECKPOINT_COVERAGE = {
    "C-ENQ-ACCEPT": ENQ_ACCEPT.instance,
    "C-ENQ-ALLOC": ENQ_ALLOC.instance,
    "C-ENQ-SNAPSHOT": ENQ_ALLOC.instance,
    "C-COMMIT-ORDER": COMMIT.instance,
    "C-COMMIT-GATING": COMMIT.instance,
    "C-EMPTY": EMPTY.instance,
    "C-REDIRECT": RECOVERY.instance,
    "C-FLUSH": RECOVERY.instance,
    "C-EXCEPTION-RESULT": RECOVERY.instance,
    "C-RESET-STATE": RECOVERY.instance,
    "C-RESET-OUTPUT": None,
    "C-DIFFTEST": None,
    "C-OBS-EXPORT": None,
}

CHECKPOINT_GAPS = {
    "C-RESET-OUTPUT": "OPEN-RESET-001: reset-period output shielding and post-release isEmpty timing need an integration contract; no bin is created.",
    "C-DIFFTEST": "OPEN-ENV-002: DIFFTEST/CONFIG_DIFFTEST_FPGA are undefined in this configuration; DPI behavior is environment-blocked.",
    "C-OBS-EXPORT": "OPEN-SPEC-001: consumer contracts for perf high bits, unexported exceptionVec bits and rabCommits/diffRat fields are missing.",
}

SCENARIO_COVERAGE = {
    "ENQ-ACCEPT-SINGLE": ENQ_ACCEPT.instance,
    "ENQ-ACCEPT-MULTI": ENQ_ACCEPT.instance,
    "ENQ-BACKPRESSURE-FULL": ENQ_ACCEPT.instance,
    "ENQ-BACKPRESSURE-BLOCK": ENQ_ACCEPT.instance,
    "ENQ-THRESHOLD-SPLIT": ENQ_ACCEPT.instance,
    "ENQ-ALLOC-FIRSTUOP": ENQ_ALLOC.instance,
    "ENQ-ALLOC-WRAP160": ENQ_ALLOC.instance,
    "ENQ-SNAPSHOT-WRITE": ENQ_ALLOC.instance,
    "ENQ-SNAPSHOT-RELEASE": ENQ_ALLOC.instance,
    "ENQ-SNAPSHOT-REDIRECT-SUPPRESS": ENQ_ALLOC.instance,
    "COMMIT-SINGLE": COMMIT.instance,
    "COMMIT-BURST-8": COMMIT.instance,
    "COMMIT-ONLY-ONE": COMMIT.instance,
    "COMMIT-NO-REPEAT": COMMIT.instance,
    "COMMIT-EMPTY": COMMIT.instance,
    "COMMIT-GATE-REDIRECT": COMMIT.instance,
    "COMMIT-GATE-FLUSH": COMMIT.instance,
    "COMMIT-GATE-WFI": COMMIT.instance,
    "COMMIT-GATE-ERROR": COMMIT.instance,
    "COMMIT-GATE-TRACE": COMMIT.instance,
    "EMPTY-AFTER-RESET": EMPTY.instance,
    "EMPTY-LAST-COMMIT": EMPTY.instance,
    "EMPTY-VALID-GATE": EMPTY.instance,
    "REDIRECT-KILL-YOUNGER": RECOVERY.instance,
    "REDIRECT-RECOVERY-ORDER": RECOVERY.instance,
    "REDIRECT-SAME-CYCLE-PRIORITY": RECOVERY.instance,
    "FLUSH-EXCEPTION": RECOVERY.instance,
    "FLUSH-PIPE-REPLAY": RECOVERY.instance,
    "FLUSH-LASTCYCLE-SUPPRESS": RECOVERY.instance,
    "EXCEPTION-RESULT-PHASE": RECOVERY.instance,
    "EXCEPTION-NO-EVENT": RECOVERY.instance,
    "RESET-STATE-INFLIGHT": RECOVERY.instance,
}

SCENARIO_GAPS = {
    "FLUSH-WBNEEDFLUSH-MAP": "Deferred: the non-contiguous writebackNeedFlush lane mapping lacks an independent execution-unit producer contract (OBS-WBNEEDFLUSH); no bin is created.",
    "FLUSH-INTERRUPT-PRIORITY": "Deferred: interrupt versus exception/flushPipe priority needs an integration contract; no independent oracle yet.",
    "RESET-OUTPUT-SHIELD": "Deferred: OPEN-RESET-001 reset-period output shielding and post-release isEmpty timing need an integration contract.",
    "DIFFTEST-REPORT": "Deferred: OPEN-ENV-002 DIFFTEST/CONFIG_DIFFTEST_FPGA are undefined; DPI reporting is environment-blocked.",
    "DIFFTRAP-COMMIT-INDICATOR": "Deferred: io_diffCommitForTrap consumer contract and internal pending/pointer semantics are unconfirmed (OBS-DIFFTRAP); no bin is created.",
    "OBS-EXPORT-AUDIT": "Deferred: OPEN-SPEC-001 consumer contracts for exported-field truncation and zero-extension are missing.",
}

SCENARIO_OUT_OF_DOMAIN = {
    "OOD-UPSTREAM-ENQ": "Upstream request encoding, permission, cancellation and hold constraints belong to the frontend/rename contract.",
    "OOD-RENAME-MAPPING": "Rename mapping, vector buffer and snapshot-slot internal encoding belong to the upper layer.",
    "OOD-EXECUTION": "Instruction execution completion, writeback data and exception source belong to the execution unit.",
    "OOD-MEMORY-DATA": "Memory data return and the LSQ data path are outside this layer.",
    "OOD-BRANCH-PREDICTION": "Branch prediction decisions and redirect walk implementation belong to upstream units.",
    "OOD-BUS-FAULT": "This DUT has no bus fault/refill response port; the result domain is not applicable.",
    "OOD-RESET-SHIELD": "Reset-period output shielding is an integration-environment responsibility (OPEN-RESET-001).",
    "OOD-DIFFTEST-ENV": "DIFFTEST DPI integration behavior is defined by the integration environment (OPEN-ENV-002).",
    "OOD-OBS-CONSUMER": "Consumer semantics of unexported fields belong to the upper-layer consumer contract (OPEN-SPEC-001).",
}


def coverage_for_checkpoint(checkpoint: str) -> CoverItem:
    for item in FORMAL_ITEMS:
        if checkpoint in item.checkpoints:
            return item
    raise KeyError(checkpoint)


def sampling_plan() -> dict:
    plan = {}
    for item in FORMAL_ITEMS + SELFCHECK_ITEMS:
        plan[item.instance] = {
            "capture": item.capture,
            "trigger": "RisingEdge(clock)",
            "fields": dict(item.point_sources),
            "crosses": tuple(cross.name for cross in item.definition.crosses),
            "checkpoints": item.checkpoints,
            "scenarios": item.scenarios,
        }
    return plan


def build_item(item: CoverItem, clock, dut) -> object:
    group = item.definition.instantiate(item.instance, capture=item.capture)
    fields = {
        source: getattr(dut, source)
        for source in dict.fromkeys(item.point_sources.values())
    }
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def build_formal_coverage(clock, dut) -> list[object]:
    return [build_item(item, clock, dut) for item in FORMAL_ITEMS]


def build_execution(backend, clock, dut) -> Execution:
    return Execution(backend, coverage=build_formal_coverage(clock, dut))


def build_selfcheck_group(clock, dut) -> object:
    return build_item(SELFCHECK, clock, dut)


def assert_selfcheck_report(group) -> dict:
    report = group.report()
    assert report.get("report_version") == 2, "unexpected coverage report version"
    reported_names = {point["name"] for point in report.get("points", ())}
    assert reported_names == set(SELFCHECK.point_names), "self-check coverage points are incomplete"
    assert report.get("has_illegal") is False, "self-check coverage recorded illegal hits"
    return report


def validate_coverage_model() -> bool:
    assert set(CHECKPOINT_COVERAGE) == set(CHECKPOINT_IDS)
    assert set(CHECKPOINT_GAPS) == {
        checkpoint for checkpoint, instance in CHECKPOINT_COVERAGE.items() if instance is None
    }
    assert set(SCENARIO_COVERAGE) == set(ACTIVE_SCENARIOS)
    assert set(SCENARIO_GAPS) == set(DEFERRED_SCENARIOS)
    assert set(SCENARIO_OUT_OF_DOMAIN) == set(OUT_OF_DOMAIN_SCENARIOS)

    known_instances = {item.instance for item in FORMAL_ITEMS}
    seen_instances = set()
    assigned_scenarios = {}
    assigned_checkpoints = {}
    for item in FORMAL_ITEMS:
        assert item.capture is True
        assert item.instance not in seen_instances
        seen_instances.add(item.instance)
        assert item.instance in known_instances
        assert len(item.point_names) == len(set(item.point_names))
        assert tuple(item.point_sources) == item.point_names
        assert set(item.point_sources) == set(item.point_names)
        for cross in item.definition.crosses:
            assert cross.name
            assert cross.description
            assert set(cross.points).issubset(item.point_names)
        for checkpoint in item.checkpoints:
            assert checkpoint in CHECKPOINT_IDS, checkpoint
            assert checkpoint in item.definition.description, (item.instance, checkpoint)
            assert checkpoint not in assigned_checkpoints, checkpoint
            assigned_checkpoints[checkpoint] = item.instance
        for name, source in item.point_sources.items():
            assert source.startswith(("in_", "out_")) or source in {"clock", "reset"}, (item.instance, name, source)
        for scenario in item.scenarios:
            assert scenario in ACTIVE_SCENARIOS, scenario
            assert scenario in item.definition.description, (item.instance, scenario)
            assert scenario not in assigned_scenarios, scenario
            assigned_scenarios[scenario] = item.instance

    assert seen_instances == known_instances
    assert set(assigned_scenarios) == set(ACTIVE_SCENARIOS)
    assert SCENARIO_COVERAGE == assigned_scenarios

    covered_checkpoints = {
        checkpoint: instance
        for checkpoint, instance in CHECKPOINT_COVERAGE.items()
        if instance is not None
    }
    assert assigned_checkpoints == covered_checkpoints
    for checkpoint, instance in covered_checkpoints.items():
        item = coverage_for_checkpoint(checkpoint)
        assert item.instance == instance
        assert item.point_names

    for checkpoint, instance in CHECKPOINT_COVERAGE.items():
        if instance is None:
            assert CHECKPOINT_GAPS[checkpoint]
        else:
            assert instance in known_instances, checkpoint

    for scenario in DEFERRED_SCENARIOS:
        assert SCENARIO_GAPS[scenario]
    for scenario in OUT_OF_DOMAIN_SCENARIOS:
        assert SCENARIO_OUT_OF_DOMAIN[scenario]

    assert SELFCHECK.capture is False
    assert tuple(SELFCHECK.point_sources) == SELFCHECK.point_names
    assert set(SELFCHECK.point_names) == set(SELFCHECK.point_sources)

    return True


__all__ = [
    "ACTIVE_SCENARIOS",
    "CHECKPOINT_COVERAGE",
    "CHECKPOINT_GAPS",
    "CHECKPOINT_IDS",
    "COMMIT",
    "CoverItem",
    "DEFERRED_SCENARIOS",
    "EMPTY",
    "ENQ_ACCEPT",
    "ENQ_ALLOC",
    "FORMAL_ITEMS",
    "OUT_OF_DOMAIN_SCENARIOS",
    "RECOVERY",
    "SCENARIO_COVERAGE",
    "SCENARIO_GAPS",
    "SCENARIO_OUT_OF_DOMAIN",
    "SELFCHECK",
    "SELFCHECK_ITEMS",
    "assert_selfcheck_report",
    "build_execution",
    "coverage_for_checkpoint",
    "sampling_plan",
    "build_formal_coverage",
    "build_item",
    "build_selfcheck_group",
    "validate_coverage_model",
]
