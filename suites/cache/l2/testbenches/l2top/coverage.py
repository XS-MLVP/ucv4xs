"""Functional coverage and sampling handoff for L2Top DefaultConfig.

The authoritative coverage model for the active verification contract starts
at ``CURRENT COVERAGE MODEL`` below.  It mirrors the 13 FG groups and 38 CK
checkpoints in ``docs/spec/design/l2top.md`` and the scenarios in
``docs/spec/verification/l2top.md``.  The older IRQ/cold helpers above that
section remain only as uncaptured compatibility fixtures for pre-existing
unit tests; they are never registered as formal coverage.
"""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


@dataclass(frozen=True)
class SamplingBinding:
    requirement: str
    checkpoint: str
    scope: str
    events: tuple[str, ...]


LEGACY_SCENARIO_BINDINGS = MappingProxyType({
    "TL-ICACHE-COLD": SamplingBinding(
        "R-TL", "CK-TL-FLOW", "active",
        ("accepted", "request", "dat0", "dat2", "d0", "d1", "settled"),
    ),
    # CK-TL-INPUT / R-TL
    "TL-A-ACCEPT": SamplingBinding(
        "R-TL", "CK-TL-INPUT", "deferred",
        ("a_wait", "public_a_fire", "last_request_beat"),
    ),

    # CK-TL-FLOW / R-TL
    "TL-D-RETURN": SamplingBinding(
        "R-TL", "CK-TL-FLOW", "deferred",
        ("d_valid", "return_buffer_in", "origin_d_fire", "response_complete"),
    ),
    "TL-D-ERROR": SamplingBinding(
        "R-TL", "CK-TL-FLOW", "deferred",
        ("origin_d_fire", "permitted_denied_or_corrupt", "response_complete"),
    ),

    # CK-PTW-QUEUE / R-TL
    "PTW-QUEUE-HISTORY": SamplingBinding(
        "R-TL", "CK-PTW-QUEUE", "deferred",
        ("two_sided_a_d_fire", "occupancy_before_edge", "recovery"),
    ),

    # CK-TL-COHERENCE / R-TL-COHERENCE
    "TL-PROBE-C": SamplingBinding(
        "R-TL-COHERENCE", "CK-TL-COHERENCE", "deferred",
        ("core_b_fire", "associated_c_fire", "coherence_compare"),
    ),
    "TL-RELEASE-D": SamplingBinding(
        "R-TL-COHERENCE", "CK-TL-COHERENCE", "deferred",
        ("core_c_fire", "release_ack_d_fire", "coherence_compare"),
    ),
    "TL-GRANT-E": SamplingBinding(
        "R-TL-COHERENCE", "CK-TL-COHERENCE", "deferred",
        ("grant_d_consumed", "associated_e_fire", "sink_retired"),
    ),
    "TL-PORT-SCOPE": SamplingBinding(
        "R-TL-COHERENCE", "CK-TL-COHERENCE", "out-of-domain",
        (),
    ),

    # CK-L2-BOUNDARY / R-L2-OBSERVABILITY
    "L2-SLICE-FLOW": SamplingBinding(
        "R-L2-OBSERVABILITY", "CK-L2-BOUNDARY", "deferred",
        ("target_a_fire", "target_d_fire", "origin_d_fire", "slice_observation"),
    ),
    "L2-SLICE-RECOVERY": SamplingBinding(
        "R-L2-OBSERVABILITY", "CK-L2-BOUNDARY", "deferred",
        ("slice_error_observed", "old_epoch_settled", "new_epoch_consumed"),
    ),

    # CK-SPEC-RESOLVE / R-SPEC-A
    "SPEC-COMMIT": SamplingBinding(
        "R-SPEC-A", "CK-SPEC-RESOLVE", "deferred",
        ("candidate_fire", "resolve_valid", "committed_indication", "target_a_fire", "origin_d_fire"),
    ),
    "SPEC-CANCEL": SamplingBinding(
        "R-SPEC-A", "CK-SPEC-RESOLVE", "deferred",
        ("candidate_fire", "resolve_valid", "cancel_no_effect_window", "survivor_consumed"),
    ),

    # CK-MMIO-ROUNDTRIP / R-MMIO
    "MMIO-EXT-READ": SamplingBinding(
        "R-MMIO", "CK-MMIO-ROUNDTRIP", "deferred",
        ("origin_a_fire", "external_a_fire", "external_d_fire", "origin_d_fire"),
    ),
    "MMIO-EXT-WRITE-ERROR": SamplingBinding(
        "R-MMIO", "CK-MMIO-ROUNDTRIP", "deferred",
        ("origin_a_fire", "external_write_fire", "external_d_fire", "origin_d_fire"),
    ),

    # CK-MMIO-WAIT / R-MMIO
    "MMIO-EXT-WAIT": SamplingBinding(
        "R-MMIO", "CK-MMIO-WAIT", "deferred",
        ("selected_head_wait", "two_sided_a_d_fire", "recovery"),
    ),
    "MMIO-NO-ROUTE": SamplingBinding(
        "R-MMIO", "CK-MMIO-WAIT", "deferred",
        ("valid_head_no_selection", "absence_window_or_terminal_response"),
    ),

    # CK-MMIO-ROUNDTRIP / R-MMIO
    "MMIO-INSTR-WRITE-SCOPE": SamplingBinding(
        "R-MMIO", "CK-MMIO-ROUNDTRIP", "out-of-domain",
        (),
    ),

    # CK-BRIDGE-FLOW / R-MMIO-CHI
    "BRIDGE-RETURN": SamplingBinding(
        "R-MMIO-CHI", "CK-BRIDGE-FLOW", "deferred",
        ("origin_a_fire", "bridge_entry_fire", "chi_req_transfer", "local_d_buffered", "origin_d_fire"),
    ),
    "BRIDGE-ERROR-RETRY": SamplingBinding(
        "R-MMIO-CHI", "CK-BRIDGE-FLOW", "deferred",
        ("bridge_error_or_retry", "bridge_entry_released", "origin_d_fire"),
    ),

    # CK-BEU-REPORT / R-BEU
    "BEU-REPORT": SamplingBinding(
        "R-BEU", "CK-BEU-REPORT", "deferred",
        ("error_input_edge", "local_register_read", "origin_d_fire", "global_and_local_irq"),
    ),
    "BEU-CONCURRENT": SamplingBinding(
        "R-BEU", "CK-BEU-REPORT", "deferred",
        ("qualified_write_error_edge", "local_d_buffered", "origin_d_fire"),
    ),

    # CK-CHI-CREDIT / R-CHI
    "CHI-MESSAGE-FLOW": SamplingBinding(
        "R-CHI", "CK-CHI-CREDIT", "deferred",
        ("link_active", "per_channel_flit_transfer", "peer_consumption", "transaction_terminal"),
    ),
    "CHI-CREDIT-WAIT": SamplingBinding(
        "R-CHI", "CK-CHI-CREDIT", "deferred",
        ("pending_and_credit_before_edge", "credit_return", "per_channel_flit_transfer"),
    ),
    "CHI-LINK-RESTART": SamplingBinding(
        "R-CHI", "CK-CHI-CREDIT", "deferred",
        ("link_inactive", "credit_epoch_reset", "link_restarted"),
    ),

    # CK-RESET-EDGE / R-RESET
    "RESET-STABLE": SamplingBinding(
        "R-RESET", "CK-RESET-EDGE", "deferred",
        ("assertion_stable_window", "release_edges", "first_valid_delivery"),
    ),
    "RESET-INFLIGHT": SamplingBinding(
        "R-RESET", "CK-RESET-EDGE", "deferred",
        ("old_epoch_inflight", "reset_assertion", "old_epoch_settled", "new_epoch_consumed"),
    ),

    # CK-SIDE-SAMPLE / R-SIDEBAND
    "SIDE-IRQ-LEVEL": SamplingBinding(
        "R-SIDEBAND", "CK-SIDE-SAMPLE", "active",
        ("observe_irq_window", "record_irq_comparison"),
    ),
    "SIDE-IRQ-OVERLAP": SamplingBinding(
        "R-SIDEBAND", "CK-SIDE-SAMPLE", "active",
        ("observe_irq_window", "record_irq_comparison"),
    ),
    "SIDE-BOOT": SamplingBinding(
        "R-SIDEBAND", "CK-SIDE-SAMPLE", "deferred",
        ("stable_hart_id", "vector_capture_edge", "core_visible_delivery"),
    ),
    "SIDE-MSI-TIME": SamplingBinding(
        "R-SIDEBAND", "CK-SIDE-SAMPLE", "deferred",
        ("valid_msi_time_edge", "post_edge_delivery", "stable_reverse_ack"),
    ),
    "SIDE-CONSUMER-SCOPE": SamplingBinding(
        "R-SIDEBAND", "CK-SIDE-SAMPLE", "out-of-domain",
        (),
    ),

    # CK-TRACE-SAMPLE / R-TRACE-STATUS
    "TRACE-GROUPS": SamplingBinding(
        "R-TRACE-STATUS", "CK-TRACE-SAMPLE", "deferred",
        ("valid_trace_inputs", "post_edge_groups", "reverse_control", "consumer_sample"),
    ),
    "TRACE-STATUS-MISS": SamplingBinding(
        "R-TRACE-STATUS", "CK-TRACE-SAMPLE", "deferred",
        ("status_post_edge", "l3_miss_sample", "l2_miss_cause"),
    ),

    # CK-PF-AUX / R-PREFETCH-TRANSLATE
    "PF-CANDIDATE": SamplingBinding(
        "R-PREFETCH-TRANSLATE", "CK-PF-AUX", "deferred",
        ("candidate_valid", "candidate_consumption", "feedback_observed"),
    ),
    "PF-TLB-PMP": SamplingBinding(
        "R-PREFETCH-TRANSLATE", "CK-PF-AUX", "deferred",
        ("tlb_request", "paired_response", "pmp_sample", "downstream_outcome"),
    ),

    # CK-HINT-PERF / R-HINT-PERF
    "HINT-CONSUME": SamplingBinding(
        "R-HINT-PERF", "CK-HINT-PERF", "deferred",
        ("valid_hint_observed", "core_hint_consumed", "identity_compared"),
    ),
    "PERF-WINDOW": SamplingBinding(
        "R-HINT-PERF", "CK-HINT-PERF", "deferred",
        ("event_window_observed", "counter_value_compared"),
    ),

    # CK-DFT-RAM / R-DFT-RAM
    "DFT-RAM-MODES": SamplingBinding(
        "R-DFT-RAM", "CK-DFT-RAM", "deferred",
        ("mode_and_clock_observed", "macro_sample", "functional_delivery_after_exit"),
    ),
    "DFT-MACRO-SCOPE": SamplingBinding(
        "R-DFT-RAM", "CK-DFT-RAM", "out-of-domain",
        (),
    ),
})

# Logical lane / RTL port suffix. Monitor builds the frozen vectors in this order.
IRQ_PORT_BINDINGS = (
    ("nmi_0", "nmi_int", "0"),
    ("nmi_1", "nmi_int", "1"),
    ("plic_0", "plic_int", "0_0"),
    ("plic_1", "plic_int", "1_0"),
    ("debug", "debug_int", "0"),
    ("clint_0", "clint_int", "0"),
    ("clint_1", "clint_int", "1"),
)
IRQ_LANE_NAMES = tuple(name for name, _, _ in IRQ_PORT_BINDINGS)
IRQ_OVERLAP_PAIRS = MappingProxyType({
    "same_family": ("nmi_0", "nmi_1"),
    "cross_family": ("plic_0", "clint_1"),
})

IRQ_LEVEL_SCENARIO = "SIDE-IRQ-LEVEL"
IRQ_OVERLAP_SCENARIO = "SIDE-IRQ-OVERLAP"
IRQ_LEVEL_PHASES = ("asserted", "held_across_edge", "cleared")
IRQ_OVERLAP_PHASES = ("baseline", "first", "overlap", "overlap_held_across_edge", "remaining", "cleared")
IRQ_GROUP_NAMES = MappingProxyType({
    IRQ_LEVEL_SCENARIO: "l2top.irq_level",
    IRQ_OVERLAP_SCENARIO: "l2top.irq_overlap",
})


def _point(name, bins, scenario):
    checkpoint = LEGACY_SCENARIO_BINDINGS[scenario].checkpoint
    return CoverPointDef(
        name, {value: Bin.values(value) for value in bins},
        description=f"{checkpoint} / {scenario}",
    )


def _irq_group(name, scenario, selection, selections, phases):
    description = f"CK-SIDE-SAMPLE / {scenario}: stable public IRQ windows"
    return CoverGroupDef(
        name,
        (
            _point(selection, selections, scenario),
            _point("observed_phase", phases, scenario),
            _point(f"compared_{selection}", selections, scenario),
            _point("compared_phase", phases, scenario),
        ),
        crosses=(
            CrossDef(f"{selection}_by_observed_phase", (selection, "observed_phase"),
                     description=description),
            CrossDef(f"{selection}_by_compared_phase",
                     (f"compared_{selection}", "compared_phase"), description=description),
        ),
        description=description,
    )


IRQ_LEVEL_COVERAGE = _irq_group(
    "irq_level", IRQ_LEVEL_SCENARIO, "lane", IRQ_LANE_NAMES, IRQ_LEVEL_PHASES,
)
IRQ_OVERLAP_COVERAGE = _irq_group(
    "irq_overlap", IRQ_OVERLAP_SCENARIO, "pair", IRQ_OVERLAP_PAIRS, IRQ_OVERLAP_PHASES,
)


@dataclass(frozen=True)
class IrqWindow:
    """Complete same-window vectors and public transaction lifecycle state.

    Monitor reads the public input/output port pairs in IRQ_PORT_BINDINGS order.
    The width tuples record the width read from this sample's ``LogicValue``;
    they are observations, not the specification expectation. ``offered`` is
    the validated request lane tuple, ``accepted`` becomes true only after the
    driver and input comparison agree, and ``completed`` becomes true only
    after the response comparison has recorded its obligation.
    """

    inputs: tuple[int, ...]
    outputs: tuple[int, ...]
    epoch: int
    edge: int
    drive_edge: int
    input_widths: tuple[int, ...] = (1,) * len(IRQ_LANE_NAMES)
    output_widths: tuple[int, ...] = (1,) * len(IRQ_LANE_NAMES)
    phase: str | None = None
    offered: tuple[str, ...] | None = None
    accepted: bool = True
    completed: bool = False

    def __post_init__(self):
        for vector in (self.inputs, self.outputs):
            if (not isinstance(vector, tuple) or len(vector) != len(IRQ_LANE_NAMES)
                    or any(bit not in (0, 1) for bit in vector)):
                raise ValueError("IRQ window requires immutable seven-lane binary vectors")
        for widths in (self.input_widths, self.output_widths):
            if (not isinstance(widths, tuple) or len(widths) != len(IRQ_LANE_NAMES)
                    or any(type(width) is not int or width < 0 for width in widths)):
                raise ValueError("IRQ window requires seven nonnegative sampled widths")
        if self.epoch < 0 or not 0 <= self.drive_edge <= self.edge:
            raise ValueError("invalid IRQ epoch or input change edge")
        if self.phase is not None and not isinstance(self.phase, str):
            raise TypeError("IRQ phase must be a string or None")
        if self.offered is not None:
            if not isinstance(self.offered, tuple) or any(
                    not isinstance(lane, str) or lane not in IRQ_LANE_NAMES
                    for lane in self.offered):
                raise ValueError("IRQ offered lanes must be immutable known lane names")
            if len(self.offered) != len(set(self.offered)):
                raise ValueError("IRQ offered lanes must not contain duplicates")
        if type(self.accepted) is not bool or type(self.completed) is not bool:
            raise TypeError("IRQ lifecycle flags must be booleans")


@dataclass(frozen=True)
class IrqObservation:
    phase: str
    window: IrqWindow


class IrqHistory:
    """One directed input history. All observations share its reset epoch."""

    def __init__(self, group, axis, selection, phases, high_lanes):
        self._group = group
        self._axis = axis
        self._selection = selection
        self._phases = dict(zip(phases, high_lanes, strict=True))
        self._next = iter(phases)
        self._phase = next(self._next, None)
        self._last_window = None
        self._pending = {}

    def _expected_lanes(self, phase: str) -> tuple[str, ...]:
        if self._phase is None or phase != self._phase:
            if self._axis == "lane" and self._phase == "baseline":
                raise ValueError("single-lane history requires an all-low baseline")
            raise ValueError(f"expected IRQ phase {self._phase!r}, got {phase!r}")
        return self._phases[phase]

    def validate_command(self, phase: str, asserted: tuple[str, ...], *, hold: bool) -> None:
        """Reject an invalid command before writing levels or waiting for an edge."""
        if not isinstance(phase, str):
            raise TypeError("IRQ phase must be a string")
        high_lanes = self._expected_lanes(phase)
        needs_hold = phase.endswith("held_across_edge")
        if hold != needs_hold:
            operation = "hold" if needs_hold else "drive"
            raise ValueError(f"IRQ phase {phase!r} requires {operation}()")
        if set(asserted) != set(high_lanes):
            raise ValueError(f"{self._selection}/{phase} requires asserted lanes {high_lanes!r}")

    def observe_irq_window(self, phase: str, window: IrqWindow) -> IrqObservation:
        """Monitor supplies one ordered, settled snapshot per directed phase.

        Single-lane baseline comparison does not contribute coverage.
        A hold phase requires an observed edge after the corresponding rise.
        """
        high_lanes = self._expected_lanes(phase)
        previous = self._last_window
        if window.inputs != tuple(int(lane in high_lanes) for lane in IRQ_LANE_NAMES):
            raise ValueError(f"unexpected input vector for {self._selection}/{phase}")
        if previous is not None and (window.epoch != previous.epoch or window.edge < previous.edge):
            raise ValueError("IRQ history must advance within one functional reset epoch")
        if phase.endswith("held_across_edge"):
            if (previous is None or window.edge == previous.edge
                    or window.drive_edge != previous.drive_edge):
                raise ValueError("held IRQ window requires stable inputs across a completed rising edge")
        elif window.drive_edge != window.edge:
            raise ValueError("IRQ transition must be sampled before the next rising edge")

        observation = IrqObservation(phase, window)
        self._sample(observed=phase)
        self._pending[phase] = observation
        self._last_window = window
        self._phase = next(self._next, None)
        return observation

    def record_irq_comparison(self, observation: IrqObservation, *,
                              compared_lanes: tuple[str, ...]) -> None:
        """Checker acknowledges the exact snapshot after comparing all lanes.

        The checker determines the comparison verdict using the frozen input
        timeline. A comparison hit represents execution of that comparison.
        """
        phase = observation.phase
        if self._pending.get(phase) is not observation:
            raise ValueError("IRQ comparison requires an outstanding observation from this history")
        if set(compared_lanes) != set(IRQ_LANE_NAMES) or len(compared_lanes) != len(IRQ_LANE_NAMES):
            raise ValueError("IRQ comparison must include each of the seven lanes")
        self._sample(compared=phase)
        del self._pending[phase]

    def finish(self) -> None:
        """Check that every required window was observed and compared."""
        if self._phase is not None or self._pending:
            raise AssertionError(
                f"{self._selection}: next IRQ phase={self._phase!r}, "
                f"uncompared windows={tuple(self._pending)}",
            )

    def _sample(self, *, observed=None, compared=None):
        if self._axis == "lane" and "baseline" in (observed, compared):
            return
        self._group.sample({
            self._axis: self._selection if observed is not None else None,
            "observed_phase": observed,
            f"compared_{self._axis}": self._selection if compared is not None else None,
            "compared_phase": compared,
        })


class _LegacyIrqCoverage:
    """Uncaptured compatibility helper for pre-existing IRQ self-tests."""

    def __init__(self, *, capture=True):
        self.irq_level = IRQ_LEVEL_COVERAGE.instantiate(
            IRQ_GROUP_NAMES[IRQ_LEVEL_SCENARIO], capture=capture,
        )
        self.irq_overlap = IRQ_OVERLAP_COVERAGE.instantiate(
            IRQ_GROUP_NAMES[IRQ_OVERLAP_SCENARIO], capture=capture,
        )

    def start_irq_level(self, lane: str) -> IrqHistory:
        if not isinstance(lane, str):
            raise TypeError("IRQ lane must be a string")
        if lane not in IRQ_LANE_NAMES:
            raise ValueError(f"unknown IRQ lane {lane!r}")
        return IrqHistory(
            self.irq_level, "lane", lane, ("baseline", *IRQ_LEVEL_PHASES),
            ((), (lane,), (lane,), ()),
        )

    def start_irq_overlap(self, pair: str) -> IrqHistory:
        if not isinstance(pair, str):
            raise TypeError("IRQ pair must be a string")
        if pair not in IRQ_OVERLAP_PAIRS:
            raise ValueError(f"unknown IRQ pair {pair!r}")
        first, second = IRQ_OVERLAP_PAIRS[pair]
        return IrqHistory(
            self.irq_overlap, "pair", pair, IRQ_OVERLAP_PHASES,
            ((), (first,), (first, second), (first, second), (second,), ()),
        )



COLD_SCENARIO = "TL-ICACHE-COLD"
COLD_GROUP = "l2top.icache_cold"
COLD_COVERAGE = CoverGroupDef(COLD_GROUP, (
    _point("checked", LEGACY_SCENARIO_BINDINGS[COLD_SCENARIO].events, COLD_SCENARIO),
))


# ---------------------------------------------------------------------------
# CURRENT COVERAGE MODEL
# ---------------------------------------------------------------------------
# Names and counts below mirror the derived contracts in docs/spec/design and
# docs/spec/verification.  A hit is emitted only from the Monitor/Checker path
# after the corresponding public/hierarchical comparison has run.  Deferred
# contexts remain explicit OPEN metadata so they cannot create a false positive
# formal goal.

@dataclass(frozen=True)
class CheckpointBinding:
    """Traceability from one design checkpoint to its formal sampling point."""

    requirement: str
    group: str
    scenario: str
    scope: str
    points: tuple[str, ...]
    comparison: str


@dataclass(frozen=True)
class DeferredGroupSpec:
    """Open FG metadata that must not create an impossible formal goal."""

    group: str
    requirements: tuple[str, ...]
    checkpoints: tuple[str, ...]
    candidates: tuple[str, ...]
    reason: str


def _cp(name, bins, association, explanation, *, weight=1):
    return CoverPointDef(
        name,
        {bin_name: Bin.values(bin_name) for bin_name in bins},
        description=f"[{association}] {explanation}",
        weight=weight,
    )


def _cross(name, points, association, explanation):
    return CrossDef(name, points, description=f"[{association}] {explanation}")


RESET_MODES = ("functional", "dft_reset", "scan_bypass")
RESET_TRANSITIONS = ("asserting", "releasing")
RESET_PHASES = (
    "async_asserted",
    "functional_lag_1",
    "functional_lag_2",
    "functional_lag_3",
    "functional_released",
    "dft_asserted",
    "dft_lag_1",
    "dft_lag_2",
    "dft_lag_3",
    "dft_released",
    "scan_asserted",
    "scan_released",
)
RSTVEC_PHASES = (
    "distinct_delivery_1",
    "distinct_delivery_2",
    "distinct_delivery_3",
    "reset_injected_hold",
    "post_reset_delivery",
)

FG_RESET_COVERAGE = CoverGroupDef(
    "FG-RESET",
    (
        _cp("reset_mode", RESET_MODES, "CK-RESETGEN",
            "ResetGen mode selected at the compared reset window."),
        _cp("reset_transition", RESET_TRANSITIONS, "CK-RESETGEN",
            "Comparator-checked external reset assertion or deassertion path."),
        _cp("reset_phase", RESET_PHASES, "CK-RESETGEN",
            "Exact checked reset_core phase including the three-cycle release lag."),
        _cp("rstvec_phase", RSTVEC_PHASES, "CK-RSTVEC",
            "Checked five-stage deliveries, reset hold and post-reset delivery; "
            "the specification's uncompared lead-in cycles are intentionally excluded."),
    ),
    crosses=(
        _cross(
            "reset_mode_by_transition",
            ("reset_mode", "reset_transition"),
            "CK-RESETGEN",
            "Every reset source is measured on both assertion and release.",
        ),
    ),
    description="FG-RESET: ResetGen behavior and reset-vector delay.",
)

MSI_ACTIONS = ("capture", "hold_valid_low", "recapture")
WFI_ACTIONS = ("rise", "hold_high", "fall")
CRITERR_ACTIONS = ("reset_zero", "rise_after_release", "fall")
HARTRESET_ACTIONS = ("reset_one", "fall_after_release", "rise")
L3MISS_ACTIONS = ("rise", "hold_high", "fall")
CLINT_ACTIONS = ("reset_valid_zero", "capture_valid", "hold_bits")

FG_CORE_STAGE_COVERAGE = CoverGroupDef(
    "FG-CORE-STAGE",
    (
        _cp("msi_action", MSI_ACTIONS, "CK-MSI-STAGE",
            "MSI valid capture, low-valid retention and recapture after comparison."),
        _cp("wfi_action", WFI_ACTIONS, "CK-WFI-STAGE",
            "WFI one-cycle stage checked on rise, hold and fall."),
        _cp("criterr_action", CRITERR_ACTIONS, "CK-CRITERR-STAGE",
            "Critical-error reset value and post-release transitions checked."),
        _cp("hartreset_action", HARTRESET_ACTIONS, "CK-HARTRESET-STAGE",
            "Hart-reset default one and both post-release transitions checked."),
        _cp("l3miss_action", L3MISS_ACTIONS, "CK-L3MISS-STAGE",
            "L3 miss one-cycle stage checked on rise, hold and fall."),
        _cp("clint_action", CLINT_ACTIONS, "CK-CLINT-STAGE",
            "CLINT valid reset/capture and data retention checked."),
    ),
    description="FG-CORE-STAGE: per-interface register and pipeline stages.",
)

TRACE_ENCODER_PAIRS = ("00", "01", "10", "11")
TRACE_GROUPS = ("group0", "group1", "group2")
TRACE_VALID = ("low", "high")
TRACE_ITYPES = ("type0", "type1", "type2", "type3")
TRACE_REG_FIELDS = ("mstatus_update", "iretire_update", "valid_update")
TRACE_CAPTURE_ACTIONS = (
    "group0_update",
    "group0_hold",
    "trap_capture",
    "trap_hold",
    "group1_update",
    "group1_hold",
    "group2_update",
    "group2_hold",
)

FG_TRACE_COVERAGE = CoverGroupDef(
    "FG-TRACE",
    (
        _cp("trace_encoder_pair", TRACE_ENCODER_PAIRS, "CK-TRACE-ENC",
            "All enable/stall input pairs checked through the one-cycle trace register."),
        _cp("trace_group", TRACE_GROUPS, "CK-TRACE-REG",
            "Each of groups 0, 1 and 2 checked through its trace register."),
        _cp("trace_group_valid", TRACE_VALID, "CK-TRACE-REG",
            "Both valid levels checked for every trace group."),
        _cp("trace_itype", TRACE_ITYPES, "CK-TRACE-REG, CK-TRACE-CAPTURE",
            "Instruction type values 0..3 checked at the trace boundary."),
        _cp("trace_reg_fields", TRACE_REG_FIELDS, "CK-TRACE-REG",
            "mstatus, iretire and group-valid one-cycle updates checked."),
        _cp("trace_capture_action", TRACE_CAPTURE_ACTIONS, "CK-TRACE-CAPTURE",
            "Per-group capture/hold and trap cause/tval gating checked."),
    ),
    crosses=(
        _cross(
            "trace_group_by_valid",
            ("trace_group", "trace_group_valid"),
            "CK-TRACE-REG",
            "Each trace group is checked with valid low and high.",
        ),
    ),
    description="FG-TRACE: encoder staging and conditional trace capture.",
)

TOPPASS_SIDEBAND = (
    "hartid_0", "hartid_1", "hartid_2", "msiack_0", "msiack_1",
)
IRQ_LANES = (
    "nmi_0", "nmi_1", "plic_0", "plic_1", "debug", "clint_0", "clint_1",
)
IRQ_LEVELS = ("low", "high")
HINT_LANES = ("hint0", "hint1")
HINT_VALID = ("valid_low", "valid_high")
HINT_KEYWORD = ("not_keyword", "keyword")
HINT_SOURCE_LOW4 = ("low4_0", "low4_1", "low4_2", "low4_3")
HINT_SOURCE_HIGH4 = ("high4_zero", "high4_nonzero")

FG_TOP_PASS_COVERAGE = CoverGroupDef(
    "FG-TOP-PASS",
    (
        _cp("toppass_sideband", TOPPASS_SIDEBAND, "CK-TOPPASS",
            "Three distinct hartId values and both msiAck levels checked combinationally."),
        _cp("irq_lane", IRQ_LANES, "CK-TOPPASS",
            "Each of the seven public interrupt lanes checked through its passthrough path."),
        _cp("irq_level", IRQ_LEVELS, "CK-TOPPASS",
            "Both levels checked for each interrupt passthrough."),
        _cp("hint_lane", HINT_LANES, "CK-HINT",
            "Both public L2 hint channels checked."),
        _cp("hint_valid", HINT_VALID, "CK-HINT",
            "Both valid levels checked for each hint channel."),
        _cp("hint_keyword", HINT_KEYWORD, "CK-HINT",
            "Both isKeyword levels checked."),
        _cp("hint_source_low4", HINT_SOURCE_LOW4, "CK-HINT",
            "Four changing low sourceId nibbles checked against the truncation model."),
        _cp("hint_source_high4", HINT_SOURCE_HIGH4, "CK-HINT",
            "High sourceId nibble probe cases include zero and nonzero values; "
            "high-four-bit correctness remains an open gap, not a positive expectation."),
    ),
    crosses=(
        _cross(
            "irq_lane_by_level",
            ("irq_lane", "irq_level"),
            "CK-TOPPASS",
            "Every interrupt lane is compared low and high.",
        ),
        _cross(
            "hint_lane_by_valid",
            ("hint_lane", "hint_valid"),
            "CK-HINT",
            "Every hint channel is compared for valid low and high.",
        ),
    ),
    description="FG-TOP-PASS: combinational passthrough and hint truncation.",
)

IMMIO_FIXED = ("opcode_get", "size_8b", "source_zero", "mask_ff", "data_zero")
IMMIO_PASSTHROUGH = ("param", "address", "mm", "nc", "corrupt")
IMMIO_ATTRS = ("attr_00", "attr_01", "attr_10", "attr_11")
IMMIO_PROGRESS = ("backpressured", "accepted", "response_once")
BUFFERS_MEMTYPES = ("mmnc_00", "mmnc_01", "mmnc_10", "mmnc_11")
BUFFERS_ROUTES = ("out0", "out1", "out2")
BUFFERS_TRANSFORM = ("source_zero_extended", "mmnc_double_swap_identity")
BUFFERS_PROGRESS = ("response_once", "out1_return", "backpressure_recovered")
XBAR_INGRESS = ("in0", "in1")
XBAR_EGRESS = ("out0", "out1", "out2")
XBAR_BOUNDARY = (
    "out0_first", "out0_last", "out1_first", "out1_last",
    "out2_low", "out2_prefix",
)
XBAR_TRANSFORM = (
    "in0_source_prefix",
    "in1_source_zero_extend",
    "out01_address_low30",
    "out2_address_full48",
    "response_source_demux",
)
XBAR_RESPONSE = ("return_in0", "return_in1")
BRIDGE_PAYLOAD = (
    "opcode", "param", "size", "source", "address",
    "mm", "nc", "mask", "data", "corrupt",
)
BRIDGE_ATTRS = ("mmnc_00", "mmnc_01", "mmnc_10", "mmnc_11")
BRIDGE_PROGRESS = ("backpressured", "consecutive_accepted", "response_complete")
BRIDGE_RESPONSE = ("response_by_source", "response_once")

FG_MMIO_COVERAGE = CoverGroupDef(
    "FG-MMIO",
    (
        _cp("immio_fixed", IMMIO_FIXED, "CK-IMMIO-0",
            "Each I-MMIO fixed request field checked after crossing the xbar boundary."),
        _cp("immio_passthrough", IMMIO_PASSTHROUGH, "CK-IMMIO-0",
            "Each preserved I-MMIO request field checked."),
        _cp("immio_attr", IMMIO_ATTRS, "CK-IMMIO-0",
            "All MM/NC attribute pairs checked on the I-MMIO route."),
        _cp("immio_progress", IMMIO_PROGRESS, "CK-IMMIO-0",
            "Backpressure, acceptance and exactly-once response checked."),
        _cp("buffers_memtype", BUFFERS_MEMTYPES, "CK-BUFFERS-1",
            "All four MM/NC pairs checked across the two buffers swaps."),
        _cp("buffers_route", BUFFERS_ROUTES, "CK-BUFFERS-1",
            "Buffers requests checked toward all three xbar exits."),
        _cp("buffers_transform", BUFFERS_TRANSFORM, "CK-BUFFERS-1",
            "Source zero-extension and double-swap identity checked."),
        _cp("buffers_progress", BUFFERS_PROGRESS, "CK-BUFFERS-1",
            "Response count, out1 return and backpressure recovery checked."),
        _cp("xbar_ingress", XBAR_INGRESS, "CK-XBAR-ROUTE",
            "Requests originated from both xbar inputs."),
        _cp("xbar_egress", XBAR_EGRESS, "CK-XBAR-ROUTE",
            "Requests observed on each of the three xbar outputs."),
        _cp("xbar_boundary", XBAR_BOUNDARY, "CK-XBAR-ROUTE",
            "First/last edges and representative out2 prefix windows checked."),
        _cp("xbar_transform", XBAR_TRANSFORM, "CK-XBAR-ROUTE",
            "Source and address transforms checked at the xbar output."),
        _cp("xbar_response", XBAR_RESPONSE, "CK-XBAR-ROUTE",
            "Responses returned to each originating xbar input."),
        _cp("bridge_payload", BRIDGE_PAYLOAD, "CK-MMIO-BRIDGE",
            "Each mmioBridge A-channel field checked for preservation."),
        _cp("bridge_attr", BRIDGE_ATTRS, "CK-MMIO-BRIDGE",
            "All MM/NC combinations checked at the mmioBridge."),
        _cp("bridge_progress", BRIDGE_PROGRESS, "CK-MMIO-BRIDGE",
            "Backpressure, consecutive acceptance and response completion checked."),
        _cp("bridge_response", BRIDGE_RESPONSE, "CK-MMIO-BRIDGE",
            "Source demux and exactly-once D response checked."),
    ),
    crosses=(
        _cross(
            "buffers_memtype_by_route",
            ("buffers_memtype", "buffers_route"),
            "CK-BUFFERS-1",
            "Every MM/NC pair is compared on every routed exit.",
        ),
        _cross(
            "xbar_ingress_by_egress",
            ("xbar_ingress", "xbar_egress"),
            "CK-XBAR-ROUTE",
            "Each xbar input is compared through each xbar output.",
        ),
    ),
    description="FG-MMIO: I-MMIO, buffers, xbar routing and mmioBridge.",
)

BEU_ERROR_RESET = ("enable_ones", "cause_zero", "accrued_zero",
                   "global_zero", "local_zero")
BEU_ERROR_KINDS = ("icache", "dcache", "uncache")
BEU_ERROR_PRIORITY = (
    "uncache_over_dcache", "uncache_over_icache", "dcache_over_icache",
)
BEU_ERROR_POLICY = (
    "enabled_capture", "disabled_no_capture",
    "accrued_when_disabled", "accrued_clear",
)
BEU_ERROR_INTERRUPT = (
    "global_asserted", "local_asserted", "global_local_independent",
)
BEU_REG_INDICES = ("word0", "word1", "word2", "word3",
                   "word4", "word5", "word6", "word7")
BEU_REG_OPS = ("get", "put")
BEU_REG_MASKS = (
    "mask0_enabled", "mask0_blocked",
    "value_byte0", "value_byte1", "value_byte2",
    "value_byte3", "value_byte4", "value_byte5",
    "index6_ignored", "index7_ignored", "outside_window_zero",
)
BEU_REG_RESPONSE = (
    "same_cycle_dvalid", "buffer_pipelined",
    "backpressure_recovered", "response_once",
)
INTBUF_LOCAL_PHASES = ("reset_zero", "rise", "fall")
INTBUF_ROUTES = ("global_only", "local_only", "both")

FG_BEU_COVERAGE = CoverGroupDef(
    "FG-BEU",
    (
        _cp("beu_error_reset", BEU_ERROR_RESET, "CK-BEU-ERR",
            "Reset defaults checked via BEU register observations."),
        _cp("beu_error_kind", BEU_ERROR_KINDS, "CK-BEU-ERR",
            "All externally injectable icache, dcache and uncache errors checked."),
        _cp("beu_error_priority", BEU_ERROR_PRIORITY, "CK-BEU-ERR",
            "Distinguishing simultaneous-error priority cases checked."),
        _cp("beu_error_policy", BEU_ERROR_POLICY, "CK-BEU-ERR",
            "Enable gating, accrued accumulation and software clear checked."),
        _cp("beu_error_interrupt", BEU_ERROR_INTERRUPT, "CK-BEU-ERR",
            "Global/local interrupt generation checked independently."),
        _cp("beu_l2_error_open", ("injection_contract_open",), "CK-BEU-ERR",
            "L2 ECC injection remains OPEN because no legal injection contract exists.",
            weight=0),
        _cp("beu_reg_index", BEU_REG_INDICES, "CK-BEU-REG",
            "All eight BEU register words checked through xbar out0."),
        _cp("beu_reg_op", BEU_REG_OPS, "CK-BEU-REG",
            "Both Get and Put operations checked."),
        _cp("beu_reg_mask", BEU_REG_MASKS, "CK-BEU-REG",
            "Enable mask, value byte masks and ignored indices checked."),
        _cp("beu_reg_response", BEU_REG_RESPONSE, "CK-BEU-REG",
            "BEU response phase, backpressure and uniqueness checked."),
        _cp("intbuf_local_phase", INTBUF_LOCAL_PHASES, "CK-INTBUF",
            "IntBuffer reset and local interrupt rise/fall checked."),
        _cp("intbuf_route", INTBUF_ROUTES, "CK-INTBUF",
            "Global and registered-local interrupt paths checked independently."),
    ),
    crosses=(
        _cross(
            "beu_reg_index_by_op",
            ("beu_reg_index", "beu_reg_op"),
            "CK-BEU-REG",
            "Every BEU register word is checked with Get and Put.",
        ),
    ),
    description="FG-BEU: error unit, register map and Interrupt buffer.",
)

PERF_CONST_LANES = ("lane3", "lane20", "lane37", "lane54")
PERF_STATES = ("idle", "active")
PERF_EVENT_LANES = tuple(
    f"event_{index:02d}" for index in range(68) if index not in {3, 20, 37, 54}
)

FG_PERF_COVERAGE = CoverGroupDef(
    "FG-PERF",
    (
        _cp("perf_const_lane", PERF_CONST_LANES, "CK-PERF-CONST",
            "Each of the four constant-zero performance outputs checked."),
        _cp("perf_state", PERF_STATES, "CK-PERF-CONST",
            "Constant outputs checked during idle and legally driven activity."),
        _cp("perf_events_open", PERF_EVENT_LANES, "CK-PERF-EVENTS",
            "All 64 performance event lanes remain OPEN until a mapping contract exists.",
            weight=0),
    ),
    crosses=(
        _cross(
            "perf_const_lane_by_state",
            ("perf_const_lane", "perf_state"),
            "CK-PERF-CONST",
            "Every constant-zero lane is checked in both required states.",
        ),
    ),
    description="FG-PERF: constant outputs and contract-pending event lanes.",
)

CHI_OPEN_BINS = (
    "tx_req", "tx_rsp", "tx_dat", "rx_rsp", "rx_dat", "rx_snp",
    "link_active_up", "link_active_down", "sysco_handshake",
    "nodeid_0", "nodeid_1", "nodeid_7ff",
)
L1L2_OPEN_BINS = (
    "lane0_response", "lane0_fields", "lane0_timing",
    "lane1_response", "lane1_user_fields", "lane1_timing",
    "lane2_ad_only", "lane2_timing",
    "ptw_forward", "ptw_response", "ptw_mask_data",
)
SPECSINK_OPEN_BINS = (
    "candidate_accept", "resolve_commit", "resolve_cancel", "committed_match",
)
L2CORE_OPEN_BINS = (
    "read", "write", "hit", "miss", "writeback", "replacement", "probe",
    "ecc_error", "l2_miss_event",
)
PREFETCH_OPEN_BINS = (
    "master_enable", "recv_enable", "pbop_enable", "vbop_enable", "cdp_enable",
    "delay_latency", "pf_recv", "l3_pf_recv",
    "feedback_stream", "feedback_stride", "feedback_berti", "feedback_sms",
    "tlb_normal", "tlb_miss", "tlb_exception", "pmp_ld", "pmp_mmio",
)
DFT_OPEN_BINS = ("functional_inactive", "sram_mode", "clock_gate_mode")

FORMAL_GROUP_DEFS = MappingProxyType({
    "FG-RESET": FG_RESET_COVERAGE,
    "FG-CORE-STAGE": FG_CORE_STAGE_COVERAGE,
    "FG-TRACE": FG_TRACE_COVERAGE,
    "FG-TOP-PASS": FG_TOP_PASS_COVERAGE,
    "FG-MMIO": FG_MMIO_COVERAGE,
    "FG-BEU": FG_BEU_COVERAGE,
    "FG-PERF": FG_PERF_COVERAGE,
})

FORMAL_GROUP_POINT_NAMES = MappingProxyType({
    "FG-RESET": ("reset_mode", "reset_transition", "reset_phase", "rstvec_phase"),
    "FG-CORE-STAGE": (
        "msi_action", "wfi_action", "criterr_action",
        "hartreset_action", "l3miss_action", "clint_action",
    ),
    "FG-TRACE": (
        "trace_encoder_pair", "trace_group", "trace_group_valid",
        "trace_itype", "trace_reg_fields", "trace_capture_action",
    ),
    "FG-TOP-PASS": (
        "toppass_sideband", "irq_lane", "irq_level", "hint_lane",
        "hint_valid", "hint_keyword", "hint_source_low4",
        "hint_source_high4",
    ),
    "FG-MMIO": (
        "immio_fixed", "immio_passthrough", "immio_attr", "immio_progress",
        "buffers_memtype", "buffers_route", "buffers_transform",
        "buffers_progress", "xbar_ingress", "xbar_egress", "xbar_boundary",
        "xbar_transform", "xbar_response", "bridge_payload", "bridge_attr",
        "bridge_progress", "bridge_response",
    ),
    "FG-BEU": (
        "beu_error_reset", "beu_error_kind", "beu_error_priority",
        "beu_error_policy", "beu_error_interrupt", "beu_l2_error_open",
        "beu_reg_index", "beu_reg_op", "beu_reg_mask", "beu_reg_response",
        "intbuf_local_phase", "intbuf_route",
    ),
    "FG-PERF": ("perf_const_lane", "perf_state", "perf_events_open"),
})

# Toffee rejects a CoverGroupDef whose every point/cross has zero weight.  The
# six deferred FGs therefore stay as explicit OPEN metadata instead of creating
# impossible positive-weight goals or fabricating a status hit.
DEFERRED_GROUP_SPECS = MappingProxyType({
    "FG-CHI": DeferredGroupSpec(
        "FG-CHI",
        ("FC-CHI-FLIT", "FC-CHI-CTRL", "FC-NODEID"),
        ("CK-CHI-FLIT", "CK-CHI-CTRL", "CK-NODEID"),
        CHI_OPEN_BINS,
        "Deferred: no legal CHI sequence, link/sysco or node-id mapping contract.",
    ),
    "FG-L1L2": DeferredGroupSpec(
        "FG-L1L2",
        ("FC-L1L2-0", "FC-L1L2-1", "FC-L1L2-2", "FC-PTW-PATH"),
        ("CK-L1L2-0", "CK-L1L2-1", "CK-L1L2-2", "CK-PTW-PATH"),
        L1L2_OPEN_BINS,
        "Deferred: TileLink/CHI protocol and PTW legality contracts are missing.",
    ),
    "FG-SPECSINK": DeferredGroupSpec(
        "FG-SPECSINK",
        ("FC-SPECSINK",),
        ("CK-SPECSINK",),
        SPECSINK_OPEN_BINS,
        "Deferred: speculative candidate/resolve/committed contract is missing.",
    ),
    "FG-L2CORE": DeferredGroupSpec(
        "FG-L2CORE",
        ("FC-L2-RW", "FC-L2-ERR", "FC-L2-MISS"),
        ("CK-L2-RW", "CK-L2-ERR", "CK-L2-MISS"),
        L2CORE_OPEN_BINS,
        "Deferred: coherence, ECC injection and miss-definition contracts are missing.",
    ),
    "FG-PREFETCH": DeferredGroupSpec(
        "FG-PREFETCH",
        ("FC-PF-CTRL", "FC-PF-RECV", "FC-PF-FDBK", "FC-TLB-IF"),
        ("CK-PF-CTRL", "CK-PF-RECV", "CK-PF-FDBK", "CK-TLB-IF"),
        PREFETCH_OPEN_BINS,
        "Deferred: prefetch and TLB/PMP semantics are missing.",
    ),
    "FG-DFT": DeferredGroupSpec(
        "FG-DFT",
        ("FC-DFT-SRAM",),
        ("CK-DFT-SRAM",),
        DFT_OPEN_BINS,
        "Deferred: DFT SRAM and clock-gating test contract is missing.",
    ),
})


def _binding(requirement, group, scenario, scope, points, comparison):
    return CheckpointBinding(
        requirement, group, scenario, scope, tuple(points), comparison,
    )


CHECKPOINT_BINDINGS = MappingProxyType({
    "CK-RESETGEN": _binding(
        "FC-RESETGEN", "FG-RESET", "S-RESETGEN", "active",
        ("reset_mode", "reset_transition", "reset_phase"),
        "After reset_core and inner-reset-value comparisons, record the checked mode/phase.",
    ),
    "CK-RSTVEC": _binding(
        "FC-RSTVEC", "FG-RESET", "S-RSTVEC", "active",
        ("rstvec_phase",),
        "After the five-stage reset-vector comparison, record the checked delay/hold phase.",
    ),
    "CK-MSI-STAGE": _binding(
        "FC-MSI-STAGE", "FG-CORE-STAGE", "S-MSI-STAGE", "active",
        ("msi_action",),
        "After valid/bits comparison at the following rising edge, record the checked action.",
    ),
    "CK-WFI-STAGE": _binding(
        "FC-WFI-STAGE", "FG-CORE-STAGE", "S-WFI-STAGE", "active",
        ("wfi_action",),
        "After the one-cycle WFI comparison, record rise/hold/fall.",
    ),
    "CK-CRITERR-STAGE": _binding(
        "FC-CRITERR-STAGE", "FG-CORE-STAGE", "S-CRITERR-STAGE", "active",
        ("criterr_action",),
        "After reset and post-release comparisons, record the checked error transition.",
    ),
    "CK-HARTRESET-STAGE": _binding(
        "FC-HARTRESET-STAGE", "FG-CORE-STAGE", "S-HARTRESET-STAGE", "active",
        ("hartreset_action",),
        "After reset-value and post-release comparisons, record the checked reset transition.",
    ),
    "CK-L3MISS-STAGE": _binding(
        "FC-L3MISS-STAGE", "FG-CORE-STAGE", "S-L3MISS-STAGE", "active",
        ("l3miss_action",),
        "After the one-cycle l3Miss comparison, record rise/hold/fall.",
    ),
    "CK-CLINT-STAGE": _binding(
        "FC-CLINT-STAGE", "FG-CORE-STAGE", "S-CLINT-STAGE", "active",
        ("clint_action",),
        "After valid/bits comparison, record reset/capture/hold.",
    ),
    "CK-TRACE-ENC": _binding(
        "FC-TRACE-ENC", "FG-TRACE", "S-TRACE-ENC", "active",
        ("trace_encoder_pair",),
        "After the encoder enable/stall pair is compared at the next edge.",
    ),
    "CK-TRACE-REG": _binding(
        "FC-TRACE-REG", "FG-TRACE", "S-TRACE-REG", "active",
        ("trace_group", "trace_group_valid", "trace_itype", "trace_reg_fields"),
        "After mstatus/group/valid/iretire/itype comparisons, record the checked fields.",
    ),
    "CK-TRACE-CAPTURE": _binding(
        "FC-TRACE-CAPTURE", "FG-TRACE", "S-TRACE-CAPTURE", "active",
        ("trace_capture_action",),
        "After capture-or-hold comparison, record the exact trace capture action.",
    ),
    "CK-TOPPASS": _binding(
        "FC-TOPPASS", "FG-TOP-PASS", "S-TOPPASS", "active",
        ("toppass_sideband", "irq_lane", "irq_level"),
        "After same-cycle passthrough equality checks, record the checked sideband/IRQ case.",
    ),
    "CK-HINT": _binding(
        "FC-HINT", "FG-TOP-PASS", "S-HINT", "active",
        ("hint_lane", "hint_valid", "hint_keyword",
         "hint_source_low4", "hint_source_high4"),
        "After low-four-bit truncation and same-cycle channel checks, record the hint case.",
    ),
    "CK-CHI-FLIT": _binding(
        "FC-CHI-FLIT", "FG-CHI", "S-CHI-FLIT", "deferred",
        ("chi_open",), "OPEN: no legal CHI sequence/oracle exists; diagnostic point stays weight 0.",
    ),
    "CK-CHI-CTRL": _binding(
        "FC-CHI-CTRL", "FG-CHI", "S-CHI-CTRL", "deferred",
        ("chi_open",), "OPEN: no CHI link/sysco contract exists; diagnostic point stays weight 0.",
    ),
    "CK-NODEID": _binding(
        "FC-NODEID", "FG-CHI", "S-NODEID", "deferred",
        ("chi_open",), "OPEN: node-id field and legal observability are undefined.",
    ),
    "CK-L1L2-0": _binding(
        "FC-L1L2-0", "FG-L1L2", "S-L1L2-0", "deferred",
        ("l1l2_open",), "OPEN: TileLink/CHI and completion-boundary contract missing.",
    ),
    "CK-L1L2-1": _binding(
        "FC-L1L2-1", "FG-L1L2", "S-L1L2-1", "deferred",
        ("l1l2_open",), "OPEN: user-field and completion-boundary contract missing.",
    ),
    "CK-L1L2-2": _binding(
        "FC-L1L2-2", "FG-L1L2", "S-L1L2-2", "deferred",
        ("l1l2_open",), "OPEN: A/D-only protocol contract missing.",
    ),
    "CK-PTW-PATH": _binding(
        "FC-PTW-PATH", "FG-L1L2", "S-PTW-PATH", "deferred",
        ("l1l2_open",), "OPEN: PTW mask/data legal request contract missing.",
    ),
    "CK-IMMIO-0": _binding(
        "FC-IMMIO-0", "FG-MMIO", "S-IMMIO-0", "active",
        ("immio_fixed", "immio_passthrough", "immio_attr", "immio_progress"),
        "After fixed-field, preserved-field and response checks at the xbar, record the checked case.",
    ),
    "CK-BUFFERS-1": _binding(
        "FC-BUFFERS-1", "FG-MMIO", "S-BUFFERS-1", "active",
        ("buffers_memtype", "buffers_route", "buffers_transform", "buffers_progress"),
        "After width/attribute/response checks across buffers, record the routed memtype case.",
    ),
    "CK-XBAR-ROUTE": _binding(
        "FC-XBAR-ROUTE", "FG-MMIO", "S-XBAR-ROUTE", "active",
        ("xbar_ingress", "xbar_egress", "xbar_boundary",
         "xbar_transform", "xbar_response"),
        "After route, boundary, transform and return-source checks, record the checked case.",
    ),
    "CK-MMIO-BRIDGE": _binding(
        "FC-MMIO-BRIDGE", "FG-MMIO", "S-MMIO-BRIDGE", "active",
        ("bridge_payload", "bridge_attr", "bridge_progress", "bridge_response"),
        "After A-field and D-return checks at the mmioBridge, record the checked case.",
    ),
    "CK-SPECSINK": _binding(
        "FC-SPECSINK", "FG-SPECSINK", "S-SPECSINK", "deferred",
        ("specsink_open",), "OPEN: candidate/resolve/committed contract missing.",
    ),
    "CK-L2-RW": _binding(
        "FC-L2-RW", "FG-L2CORE", "S-L2-RW", "deferred",
        ("l2core_open",), "OPEN: coherence protocol and independent memory model missing.",
    ),
    "CK-L2-ERR": _binding(
        "FC-L2-ERR", "FG-L2CORE", "S-L2-ERR", "deferred",
        ("l2core_open",), "OPEN: legal ECC injection contract missing.",
    ),
    "CK-L2-MISS": _binding(
        "FC-L2-MISS", "FG-L2CORE", "S-L2-MISS", "deferred",
        ("l2core_open",), "OPEN: miss definition and legal hit/miss sequence missing.",
    ),
    "CK-BEU-ERR": _binding(
        "FC-BEU-ERR", "FG-BEU", "S-BEU-ERR", "active",
        ("beu_error_reset", "beu_error_kind", "beu_error_priority",
         "beu_error_policy", "beu_error_interrupt", "beu_l2_error_open"),
        "After status-register and interrupt comparisons, record the checked external-error case; "
        "the L2 injection diagnostic remains OPEN and weight 0.",
    ),
    "CK-BEU-REG": _binding(
        "FC-BEU-REG", "FG-BEU", "S-BEU-REG", "active",
        ("beu_reg_index", "beu_reg_op", "beu_reg_mask", "beu_reg_response"),
        "After BEU read/write/mask and response-phase comparisons, record the checked word case.",
    ),
    "CK-INTBUF": _binding(
        "FC-INTBUF", "FG-BEU", "S-INTBUF", "active",
        ("intbuf_local_phase", "intbuf_route"),
        "After local-delay and global/independent-route comparisons, record the checked phase/route.",
    ),
    "CK-PF-CTRL": _binding(
        "FC-PF-CTRL", "FG-PREFETCH", "S-PF-CTRL", "deferred",
        ("prefetch_open",), "OPEN: prefetch control semantics and observable effect missing.",
    ),
    "CK-PF-RECV": _binding(
        "FC-PF-RECV", "FG-PREFETCH", "S-PF-RECV", "deferred",
        ("prefetch_open",), "OPEN: prefetch receive acceptance/side-effect contract missing.",
    ),
    "CK-PF-FDBK": _binding(
        "FC-PF-FDBK", "FG-PREFETCH", "S-PF-FDBK", "deferred",
        ("prefetch_open",), "OPEN: prefetch feedback encoding contract missing.",
    ),
    "CK-TLB-IF": _binding(
        "FC-TLB-IF", "FG-PREFETCH", "S-TLB-IF", "deferred",
        ("prefetch_open",), "OPEN: TLB/PMP response contract missing.",
    ),
    "CK-DFT-SRAM": _binding(
        "FC-DFT-SRAM", "FG-DFT", "S-DFT-SRAM", "deferred",
        ("dft_open",), "OPEN: DFT SRAM/clock-gate test contract missing.",
    ),
    "CK-PERF-CONST": _binding(
        "FC-PERF-CONST", "FG-PERF", "S-PERF-CONST", "active",
        ("perf_const_lane", "perf_state"),
        "After each constant output is compared in idle/active context, record the lane/state.",
    ),
    "CK-PERF-EVENTS": _binding(
        "FC-PERF-EVENTS", "FG-PERF", "S-PERF-EVENTS", "deferred",
        ("perf_events_open",), "OPEN: event mapping/counting contract missing; point stays weight 0.",
    ),
})


def _reset_cases():
    cases = {
        "functional_asserted": {
            "reset_mode": "functional",
            "reset_transition": "asserting",
            "reset_phase": "async_asserted",
        },
        "functional_release_lag_1": {
            "reset_mode": "functional",
            "reset_transition": "releasing",
            "reset_phase": "functional_lag_1",
        },
        "functional_release_lag_2": {
            "reset_mode": "functional",
            "reset_transition": "releasing",
            "reset_phase": "functional_lag_2",
        },
        "functional_release_lag_3": {
            "reset_mode": "functional",
            "reset_transition": "releasing",
            "reset_phase": "functional_lag_3",
        },
        "functional_released": {
            "reset_mode": "functional",
            "reset_transition": "releasing",
            "reset_phase": "functional_released",
        },
        "dft_asserted": {
            "reset_mode": "dft_reset",
            "reset_transition": "asserting",
            "reset_phase": "dft_asserted",
        },
        "dft_release_lag_1": {
            "reset_mode": "dft_reset",
            "reset_transition": "releasing",
            "reset_phase": "dft_lag_1",
        },
        "dft_release_lag_2": {
            "reset_mode": "dft_reset",
            "reset_transition": "releasing",
            "reset_phase": "dft_lag_2",
        },
        "dft_release_lag_3": {
            "reset_mode": "dft_reset",
            "reset_transition": "releasing",
            "reset_phase": "dft_lag_3",
        },
        "dft_released": {
            "reset_mode": "dft_reset",
            "reset_transition": "releasing",
            "reset_phase": "dft_released",
        },
        "scan_asserted": {
            "reset_mode": "scan_bypass",
            "reset_transition": "asserting",
            "reset_phase": "scan_asserted",
        },
        "scan_released": {
            "reset_mode": "scan_bypass",
            "reset_transition": "releasing",
            "reset_phase": "scan_released",
        },
    }
    return cases


def _trace_reg_cases():
    return {
        "g0_low_type0": {
            "trace_group": "group0", "trace_group_valid": "low",
            "trace_itype": "type0", "trace_reg_fields": "mstatus_update",
        },
        "g0_high_type1": {
            "trace_group": "group0", "trace_group_valid": "high",
            "trace_itype": "type1", "trace_reg_fields": "iretire_update",
        },
        "g1_low_type2": {
            "trace_group": "group1", "trace_group_valid": "low",
            "trace_itype": "type2", "trace_reg_fields": "valid_update",
        },
        "g1_high_type3": {
            "trace_group": "group1", "trace_group_valid": "high",
            "trace_itype": "type3", "trace_reg_fields": "mstatus_update",
        },
        "g2_low_type0": {
            "trace_group": "group2", "trace_group_valid": "low",
            "trace_itype": "type0", "trace_reg_fields": "iretire_update",
        },
        "g2_high_type1": {
            "trace_group": "group2", "trace_group_valid": "high",
            "trace_itype": "type1", "trace_reg_fields": "valid_update",
        },
    }


def _irq_cases():
    return {
        f"{lane}_{level}": {"irq_lane": lane, "irq_level": level}
        for lane in IRQ_LANES
        for level in IRQ_LEVELS
    }


def _hint_cases():
    cases = {}
    for lane_index, lane in enumerate(HINT_LANES):
        for source_index in range(4):
            valid = HINT_VALID[(lane_index + source_index) % 2]
            keyword = HINT_KEYWORD[(lane_index + (source_index // 2)) % 2]
            high4 = HINT_SOURCE_HIGH4[(lane_index + source_index) % 2]
            cases[f"{lane}_source{source_index}"] = {
                "hint_lane": lane,
                "hint_valid": valid,
                "hint_keyword": keyword,
                "hint_source_low4": HINT_SOURCE_LOW4[source_index],
                "hint_source_high4": high4,
            }
    return cases


def _buffer_cases():
    cases = {}
    transform = list(BUFFERS_TRANSFORM)
    progress = list(BUFFERS_PROGRESS)
    index = 0
    for memtype in BUFFERS_MEMTYPES:
        for route in BUFFERS_ROUTES:
            payload = {
                "buffers_memtype": memtype,
                "buffers_route": route,
            }
            if index < len(transform):
                payload["buffers_transform"] = transform[index]
            if index < len(progress):
                payload["buffers_progress"] = progress[index]
            cases[f"{memtype}_{route}"] = payload
            index += 1
    for item in BUFFERS_TRANSFORM:
        cases[f"transform_{item}"] = {"buffers_transform": item}
    for item in BUFFERS_PROGRESS:
        cases[f"progress_{item}"] = {"buffers_progress": item}
    return cases


def _xbar_cases():
    cases = {}
    for ingress in XBAR_INGRESS:
        for egress in XBAR_EGRESS:
            cases[f"{ingress}_to_{egress}"] = {
                "xbar_ingress": ingress,
                "xbar_egress": egress,
            }
    cases.update({f"boundary_{item}": {"xbar_boundary": item}
                  for item in XBAR_BOUNDARY})
    cases.update({f"transform_{item}": {"xbar_transform": item}
                  for item in XBAR_TRANSFORM})
    cases.update({f"return_{item}": {"xbar_response": item}
                  for item in XBAR_RESPONSE})
    return cases


def _single_point_cases(prefix, point, values):
    return {f"{prefix}_{value}": {point: value} for value in values}


def _beu_reg_cases():
    cases = {
        f"{index}_{op}": {
            "beu_reg_index": index,
            "beu_reg_op": op,
        }
        for index in BEU_REG_INDICES
        for op in BEU_REG_OPS
    }
    cases.update(_single_point_cases("mask", "beu_reg_mask", BEU_REG_MASKS))
    cases.update(_single_point_cases("resp", "beu_reg_response", BEU_REG_RESPONSE))
    return cases


def _perf_cases():
    return {
        f"{lane}_{state}": {
            "perf_const_lane": lane,
            "perf_state": state,
        }
        for lane in PERF_CONST_LANES
        for state in PERF_STATES
    }


SAMPLE_CASES = MappingProxyType({
    "CK-RESETGEN": MappingProxyType(_reset_cases()),
    "CK-RSTVEC": MappingProxyType(
        _single_point_cases("rstvec", "rstvec_phase", RSTVEC_PHASES)),
    "CK-MSI-STAGE": MappingProxyType(
        _single_point_cases("msi", "msi_action", MSI_ACTIONS)),
    "CK-WFI-STAGE": MappingProxyType(
        _single_point_cases("wfi", "wfi_action", WFI_ACTIONS)),
    "CK-CRITERR-STAGE": MappingProxyType(
        _single_point_cases("criterr", "criterr_action", CRITERR_ACTIONS)),
    "CK-HARTRESET-STAGE": MappingProxyType(
        _single_point_cases("hartreset", "hartreset_action", HARTRESET_ACTIONS)),
    "CK-L3MISS-STAGE": MappingProxyType(
        _single_point_cases("l3miss", "l3miss_action", L3MISS_ACTIONS)),
    "CK-CLINT-STAGE": MappingProxyType(
        _single_point_cases("clint", "clint_action", CLINT_ACTIONS)),
    "CK-TRACE-ENC": MappingProxyType(
        _single_point_cases("encoder", "trace_encoder_pair", TRACE_ENCODER_PAIRS)),
    "CK-TRACE-REG": MappingProxyType(_trace_reg_cases()),
    "CK-TRACE-CAPTURE": MappingProxyType(
        _single_point_cases("capture", "trace_capture_action", TRACE_CAPTURE_ACTIONS)),
    "CK-TOPPASS": MappingProxyType({
        **_single_point_cases("sideband", "toppass_sideband", TOPPASS_SIDEBAND),
        **_irq_cases(),
    }),
    "CK-HINT": MappingProxyType(_hint_cases()),
    "CK-IMMIO-0": MappingProxyType({
        **_single_point_cases("fixed", "immio_fixed", IMMIO_FIXED),
        **_single_point_cases("pass", "immio_passthrough", IMMIO_PASSTHROUGH),
        **_single_point_cases("attr", "immio_attr", IMMIO_ATTRS),
        **_single_point_cases("progress", "immio_progress", IMMIO_PROGRESS),
    }),
    "CK-BUFFERS-1": MappingProxyType(_buffer_cases()),
    "CK-XBAR-ROUTE": MappingProxyType(_xbar_cases()),
    "CK-MMIO-BRIDGE": MappingProxyType({
        **_single_point_cases("payload", "bridge_payload", BRIDGE_PAYLOAD),
        **_single_point_cases("attr", "bridge_attr", BRIDGE_ATTRS),
        **_single_point_cases("progress", "bridge_progress", BRIDGE_PROGRESS),
        **_single_point_cases("response", "bridge_response", BRIDGE_RESPONSE),
    }),
    "CK-BEU-ERR": MappingProxyType({
        **_single_point_cases("reset", "beu_error_reset", BEU_ERROR_RESET),
        **_single_point_cases("kind", "beu_error_kind", BEU_ERROR_KINDS),
        **_single_point_cases("priority", "beu_error_priority", BEU_ERROR_PRIORITY),
        **_single_point_cases("policy", "beu_error_policy", BEU_ERROR_POLICY),
        **_single_point_cases("interrupt", "beu_error_interrupt", BEU_ERROR_INTERRUPT),
    }),
    "CK-BEU-REG": MappingProxyType(_beu_reg_cases()),
    "CK-INTBUF": MappingProxyType({
        **_single_point_cases("local", "intbuf_local_phase", INTBUF_LOCAL_PHASES),
        **_single_point_cases("route", "intbuf_route", INTBUF_ROUTES),
    }),
    "CK-PERF-CONST": MappingProxyType(_perf_cases()),
})


class L2TopCoverage(_LegacyIrqCoverage):
    """Formal L2Top coverage plus uncaptured legacy compatibility helpers.

    The thirteen formal groups use one manual sampling path: a monitor captures
    an immutable snapshot, its checker compares the fields, and then calls
    :meth:`record_comparison` with the exact checked case.  Sampling never
    substitutes an expected value for an observed result and never changes a
    checker verdict.
    """

    def __init__(self, *, capture=True):
        # Legacy IRQ histories are test-only compatibility and never feed the
        # formal functional-coverage report.
        super().__init__(capture=False)
        self._formal_capture = capture
        self.formal_groups = MappingProxyType({
            group_id: definition.instantiate(
                f"l2top.{group_id}", capture=capture,
            )
            for group_id, definition in FORMAL_GROUP_DEFS.items()
        })

    @property
    def execution_groups(self):
        """Groups to hand to an Execution when no manual monitor path is used."""
        return tuple(self.formal_groups.values())

    def record_comparison(self, checkpoint, case, *, metadata=None):
        """Record a checked case after the caller's independent comparison ran.

        Callers must invoke this only from the single monitor/checker consumer
        path.  A true FAIL is still a comparison event, so callers may record
        it for failure triage; coverage never turns that failure into PASS.
        """
        if checkpoint not in CHECKPOINT_BINDINGS:
            raise ValueError(f"unknown checkpoint {checkpoint!r}")
        binding = CHECKPOINT_BINDINGS[checkpoint]
        if binding.scope != "active":
            raise ValueError(
                f"{checkpoint} is OPEN/deferred and cannot receive a formal hit"
            )
        cases = SAMPLE_CASES.get(checkpoint)
        if not cases or case not in cases:
            raise ValueError(f"unknown sampling case {checkpoint}/{case!r}")
        payload = cases[case]
        point_names = FORMAL_GROUP_POINT_NAMES[binding.group]
        unknown = set(payload) - set(point_names)
        if unknown:
            raise ValueError(
                f"{checkpoint}/{case} names fields outside {binding.group}: {sorted(unknown)}"
            )
        full_sample = {name: payload.get(name) for name in point_names}
        context = {
            "checkpoint": checkpoint,
            "requirement": binding.requirement,
            "scenario": binding.scenario,
            "case": case,
        }
        if metadata:
            context.update({str(key): value for key, value in metadata.items()})
        return self.formal_groups[binding.group].sample(
            full_sample, metadata=context,
        )

    def compare_and_record(
        self, checkpoint, case, expected, actual, *, metadata=None,
    ):
        """Compare one checked projection, record the observation, then assert.

        Recording happens before the assertion so a real mismatch remains in
        the coverage snapshot and is not mistaken for an absent stimulus.
        """
        matched = expected == actual
        context = dict(metadata or {})
        context.update({
            "matched": matched,
            "expected_repr": repr(expected),
            "actual_repr": repr(actual),
        })
        self.record_comparison(checkpoint, case, metadata=context)
        if not matched:
            raise AssertionError(
                f"{checkpoint}/{case}: expected {expected!r}, got {actual!r}"
            )
