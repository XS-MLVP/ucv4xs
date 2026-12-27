"""Monitor-sampled functional coverage for CoupledL2.

The verification specification owns stimulus legality, comparisons and completion.
This module records observed equivalence classes and preserves their contract IDs.
"""

from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import re
from typing import Mapping

import yaml
from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


@dataclass(frozen=True)
class ScenarioCoverage:
    checkpoint: str
    requirement: str
    outcomes: tuple[str, ...]


# Family IDs match the design contract. The observation identifies the monitor
# tap(s) needed to classify samples. Use only one monitor sampling path per group.
FAMILY_OBSERVATIONS = {
    "G-SAMPLE": "Functional rising-edge snapshots, reset generations and late effects",
    "G-BIND": "Native wrapper names, directions and widths",
    "G-L1-AC": "Per-slice A and C handshakes and local admission",
    "G-L1-BD": "Per-slice B and D handshakes, full identities and D gating",
    "G-L1-E": "Valid E sink delivery and individual Grant resource release",
    "G-CACHE": "Directory, data, probe, writeback and actual resource allocation",
    "G-MMIO-A": "Public MMIO A and actual selected bridge entry",
    "G-MMIO-D": "Public MMIO D and separately observed bridge entry release",
    "G-CHI-ROUTE": "CHI arbiter winner, decoded target handshakes and stash dequeue",
    "G-CHI-LINK": "Directional link state, channel credit, pending and transmitted flit",
    "G-CHI-TXN": "Target acceptance, data segment identities and protocol credit",
    "G-HINT": "Public notices and internal candidate, winner and actual acceptance",
    "G-PREFETCH": "Ordinary receiver stages, stash queue and feedback observation",
    "G-TLB": "Public requests and responses, consumer pending state and PMP result",
    "G-CONFIG": "Public configuration and actual consumer sampling",
    "G-DFT": "DFT control fanout, selected SRAM clocks and local MBIST boundary",
    "G-ERROR": "Public error valid and address, local error sources and protocol fields",
    "G-METRICS": "Per-slice miss and indexed source values with their public snapshot",
}

CHECKPOINT_FAMILY = {
    "C-SAMPLE": "G-SAMPLE",
    "C-OPEN-004": "G-SAMPLE",
    "C-BIND": "G-BIND",
    "C-L1-A": "G-L1-AC",
    "C-L1-C": "G-L1-AC",
    "C-OPEN-006": "G-L1-AC",
    "C-L1-B": "G-L1-BD",
    "C-L1-D": "G-L1-BD",
    "C-L1-CROSS": "G-L1-BD",
    "C-L1-E": "G-L1-E",
    "C-GRANT-RELEASE": "G-L1-E",
    "C-CACHE-PATH": "G-CACHE",
    "C-OPEN-001": "G-CACHE",
    "C-OPEN-010": "G-CACHE",
    "C-MMIO-A": "G-MMIO-A",
    "C-OPEN-002": "G-MMIO-A",
    "C-MMIO-D": "G-MMIO-D",
    "C-MMIO-RETURN": "G-MMIO-D",
    "C-SHARED-CHI": "G-CHI-ROUTE",
    "C-CHI-LINK": "G-CHI-LINK",
    "C-OPEN-009": "G-CHI-LINK",
    "C-CHI-TXN": "G-CHI-TXN",
    "C-CHI-RETRY": "G-CHI-TXN",
    "C-HINT": "G-HINT",
    "C-HINT-ACCEPT": "G-HINT",
    "C-OPEN-007": "G-HINT",
    "C-PF-RX": "G-PREFETCH",
    "C-PF-FEEDBACK": "G-PREFETCH",
    "C-TLB-PMP": "G-TLB",
    "C-OPEN-008": "G-TLB",
    "C-CONFIG": "G-CONFIG",
    "C-OPEN-005": "G-CONFIG",
    "C-DFT-MBIST": "G-DFT",
    "C-MBIST-LOCAL": "G-DFT",
    "C-OPEN-003": "G-DFT",
    "C-ERROR": "G-ERROR",
    "C-ERROR-PRECISION": "G-ERROR",
    "C-OPEN-011": "G-ERROR",
    "C-MISS": "G-METRICS",
    "C-PERF": "G-METRICS",
}

# Each row belongs to the matching behavior_matrix scenario in the verification
# contract. An empty outcome tuple records transfer to another harness.
SCENARIOS = {
    "SC-BIND": ScenarioCoverage("C-BIND", "CL2-BIND", ("exact_port_metadata",)),
    "SC-SAMPLE-IDLE": ScenarioCoverage(
        "C-SAMPLE", "CL2-SAMPLE",
        (
            "quiescent_reset",
            "quiescent_released",
            "marker_00",
            "marker_11",
            "marker_10",
            "marker_01",
            "post_rise_marker_change",
        ),
    ),
    "SC-SAMPLE-TRANSFER": ScenarioCoverage(
        "C-SAMPLE", "CL2-SAMPLE",
        ("concurrent_accepted", "stalled"),
    ),
    "SC-L1-A-WAIT": ScenarioCoverage(
        "C-L1-A", "CL2-L1-A",
        ("accepted", "waited", "accepted_after_wait", "permitted_withdrawal"),
    ),
    "SC-L1-B-PROBE": ScenarioCoverage(
        "C-L1-B", "CL2-L1-B",
        (
            "immediate_accept",
            "held_then_accepted",
            "same_slice_address_precision",
            "different_slice_address",
        ),
    ),
    "SC-L1-C-PROBE": ScenarioCoverage(
        "C-L1-C", "CL2-L1-C",
        ("no_data", "data_first", "data_continuation", "data_last", "wait"),
    ),
    "SC-L1-C-RELEASE": ScenarioCoverage("C-L1-C", "CL2-L1-C", ("clean_release", "data_release")),
    "SC-L1-D-BEATS": ScenarioCoverage(
        "C-L1-D", "CL2-L1-D",
        (
            "single_no_data",
            "data_first",
            "data_last",
            "first_wait",
            "continuation_wait",
            "local_gating",
        ),
    ),
    "SC-L1-D-ERROR": ScenarioCoverage(
        "C-L1-D", "CL2-L1-D",
        ("normal", "protocol_error", "protection_error"),
    ),
    "SC-L1-D-CROSS": ScenarioCoverage(
        "C-L1-CROSS", "CL2-L1-D",
        ("same_source_one_stalled", "same_source_both_accepted", "distinct_source_control"),
    ),
    "SC-L1-D-REUSE": ScenarioCoverage(
        "C-L1-D", "CL2-L1-D",
        ("old_generation_drained", "new_generation_accepted"),
    ),
    "SC-L1-E-EVENT": ScenarioCoverage("C-L1-E", "CL2-L1-E", ("idle", "grant_acknowledged")),
    "SC-GRANT-RETURN": ScenarioCoverage(
        "C-GRANT-RELEASE", "CL2-GRANT-RELEASE",
        ("grant_slot_released", "mshr_released", "queue_released", "reallocated"),
    ),
    "SC-CACHE-DATA": ScenarioCoverage("C-CACHE-PATH", "CL2-CACHE-PATH", ("cold_refill", "hot_reuse")),
    "SC-CACHE-EVICT": ScenarioCoverage(
        "C-CACHE-PATH", "CL2-CACHE-PATH",
        ("clean_victim", "dirty_victim", "concurrent_probe"),
    ),
    "SC-MMIO-A-LANES": ScenarioCoverage(
        "C-MMIO-A", "CL2-MMIO-A",
        ("low_lane", "high_lane", "sparse_mask", "wait_then_accept"),
    ),
    "SC-MMIO-D-NORMAL": ScenarioCoverage(
        "C-MMIO-D", "CL2-MMIO-D",
        ("read_data", "write_ack", "read_after_stall", "write_after_stall"),
    ),
    "SC-MMIO-D-ERROR": ScenarioCoverage("C-MMIO-D", "CL2-MMIO-D", ("normal", "permitted_error")),
    "SC-MMIO-RETURN": ScenarioCoverage(
        "C-MMIO-RETURN", "CL2-MMIO-RETURN",
        ("upstream_first", "downstream_first", "entry_reused"),
    ),
    "SC-CHI-ROUTE": ScenarioCoverage(
        "C-SHARED-CHI", "CL2-SHARED-CHI",
        ("cache_wins", "mmio_wins", "cache_rsp", "cache_dat", "mmio_rsp", "mmio_dat"),
    ),
    "SC-CHI-SNP-ROUTE": ScenarioCoverage(
        "C-SHARED-CHI", "CL2-SHARED-CHI",
        ("slice_0", "slice_1", "slice_2", "slice_3", "received_target_waits"),
    ),
    "SC-CHI-STASH-RETURN": ScenarioCoverage(
        "C-SHARED-CHI", "CL2-SHARED-CHI",
        ("stash_rsp_consumed", "stash_dat_dequeued"),
    ),
    "SC-PARENT-ROUTE": ScenarioCoverage("C-SHARED-CHI", "CL2-SHARED-CHI", ()),
    "SC-CHI-LINK": ScenarioCoverage(
        "C-CHI-LINK", "CL2-CHI-LINK",
        (
            "tx_activated",
            "rx_activated",
            "system_coherent",
            "tx_with_credit",
            "tx_credit_exhausted",
            "tx_credit_recovered",
            "rx_with_credit",
            "rx_credit_recovered",
        ),
    ),
    "SC-CHI-TXN": ScenarioCoverage(
        "C-CHI-TXN", "CL2-CHI-TXN",
        ("single_segment", "multiple_segments", "terminal_ack", "terminal_error"),
    ),
    "SC-CHI-RETRY": ScenarioCoverage(
        "C-CHI-RETRY", "CL2-CHI-RETRY",
        ("matching_waiter", "other_waiter", "protocol_credit_consumed", "retried"),
    ),
    "SC-HINT-NOTIFY": ScenarioCoverage(
        "C-HINT", "CL2-HINT",
        ("one_group", "both_groups", "same_group_spacing"),
    ),
    "SC-HINT-ACCEPT": ScenarioCoverage(
        "C-HINT-ACCEPT", "CL2-HINT-ACCEPT",
        ("empty", "blocked", "accepted_no_data", "accepted_data"),
    ),
    "SC-PF-RX": ScenarioCoverage(
        "C-PF-RX", "CL2-PF-RX",
        ("consecutive_candidates", "idle_gap", "enabled", "disabled"),
    ),
    "SC-PF-RX-STASH": ScenarioCoverage("C-PF-RX", "CL2-PF-RX", ("accepted", "bypass", "overwrite")),
    "SC-PF-FEEDBACK": ScenarioCoverage(
        "C-PF-FEEDBACK", "CL2-PF-FEEDBACK",
        ("updated", "held", "disabled_transition"),
    ),
    "SC-TLB-PMP": ScenarioCoverage(
        "C-TLB-PMP", "CL2-TLB-PMP",
        (
            "translated",
            "translation_miss",
            "page_fault",
            "guest_page_fault",
            "access_fault",
            "pmp_allowed",
            "pmp_denied",
        ),
    ),
    "SC-TLB-PMP-OVERLAP": ScenarioCoverage(
        "C-TLB-PMP", "CL2-TLB-PMP",
        ("concurrent_candidates", "selected_vbop", "selected_cdp", "old_response_new_request"),
    ),
    "SC-CONFIG": ScenarioCoverage(
        "C-CONFIG", "CL2-CONFIG",
        ("fixed", "quiescent_switch", "permitted_inflight_switch"),
    ),
    "SC-DFT-PASSIVE": ScenarioCoverage(
        "C-DFT-MBIST", "CL2-DFT-MBIST",
        ("functional_phase", "auxiliary_phase", "isolated_access", "functional_restore"),
    ),
    "SC-MBIST-LOCAL": ScenarioCoverage("C-MBIST-LOCAL", "CL2-MBIST-LOCAL", ()),
    "SC-ERROR-VALID": ScenarioCoverage(
        "C-ERROR", "CL2-ERROR",
        ("quiet", "single_report", "concurrent_sources", "protocol_error"),
    ),
    "SC-ERROR-PRECISION": ScenarioCoverage(
        "C-ERROR-PRECISION", "CL2-ERROR-PRECISION",
        ("full_address", "same_slice_high_bits", "different_slice"),
    ),
    "SC-MISS-LEVEL": ScenarioCoverage(
        "C-MISS", "CL2-MISS-PERF",
        ("no_miss", "single_slice", "overlapping_slices"),
    ),
    "SC-PERF-SAMPLE": ScenarioCoverage(
        "C-PERF", "CL2-PERF-SAMPLE",
        ("indexed_pulse", "sustained_window"),
    ),
    "SC-ENCODINGS": ScenarioCoverage(
        "C-OPEN-006", "OPEN-006",
        ("permitted_encoding",),
    ),
    "SC-OPEN-001": ScenarioCoverage(
        "C-OPEN-001", "OPEN-001",
        ("empty", "one_remaining", "full", "reallocated"),
    ),
    "SC-OPEN-002": ScenarioCoverage(
        "C-OPEN-002", "OPEN-002",
        ("valid_address_domain", "permitted_error_order", "entry_reused"),
    ),
    "SC-OPEN-003": ScenarioCoverage(
        "C-OPEN-003", "OPEN-003",
        ("authorized_switch", "functional_isolation"),
    ),
    "SC-OPEN-004": ScenarioCoverage(
        "C-OPEN-004", "OPEN-004",
        ("idle", "waiting", "accepted", "delivered"),
    ),
    "SC-OPEN-004-LATE": ScenarioCoverage(
        "C-OPEN-004", "OPEN-004",
        ("late_old_arrival", "new_completion"),
    ),
    "SC-OPEN-005": ScenarioCoverage("C-OPEN-005", "OPEN-005", ("applied", "disabled_drained")),
    "SC-OPEN-006": ScenarioCoverage("C-OPEN-006", "OPEN-006", ("legal_beat_history", "permitted_reuse")),
    "SC-OPEN-007": ScenarioCoverage(
        "C-OPEN-007", "OPEN-007",
        ("eligible_winner", "group_overlap", "suppressed"),
    ),
    "SC-OPEN-008": ScenarioCoverage(
        "C-OPEN-008", "OPEN-008",
        ("correlated_response", "permission_priority"),
    ),
    "SC-OPEN-009": ScenarioCoverage(
        "C-OPEN-009", "OPEN-009",
        ("link_credit", "protocol_credit", "opcode_completed"),
    ),
    "SC-OPEN-010": ScenarioCoverage(
        "C-OPEN-010", "OPEN-010",
        ("legal_address", "permission_changed", "refill_completed"),
    ),
    "SC-OPEN-011": ScenarioCoverage(
        "C-OPEN-011", "OPEN-011",
        ("authorized_injection", "error_mapped", "full_precision"),
    ),
}


# Paired axes record a common snapshot or transaction history. These are the
# combinations specified by the directed controls, with their own target.
CROSSES = {
    "SC-SAMPLE-IDLE": (
        "ready_pair", "rise",
        ("b0_ready", "d3_ready"),
        (("low", "high"), ("low", "high")),
        (("low", "low"), ("low", "high"), ("high", "low"), ("high", "high")),
    ),
    "SC-L1-D-CROSS": (
        "source_x_delivery", "rise",
        ("source_relation", "d_delivery"),
        (("same", "different"), ("one_stalled", "both_accepted")),
        (("same", "one_stalled"), ("same", "both_accepted"), ("different", "one_stalled")),
    ),
    "SC-MMIO-D-NORMAL": (
        "response_x_wait", "rise",
        ("response_kind", "d_history"),
        (("read_data", "write_ack"), ("immediate", "after_wait")),
        (
            ("read_data", "immediate"), ("read_data", "after_wait"),
            ("write_ack", "immediate"), ("write_ack", "after_wait"),
        ),
    ),
}

CROSS_OUTCOME_AXES = {
    ("SC-SAMPLE-IDLE", "marker_00"): ("low", "low"),
    ("SC-SAMPLE-IDLE", "marker_01"): ("low", "high"),
    ("SC-SAMPLE-IDLE", "marker_10"): ("high", "low"),
    ("SC-SAMPLE-IDLE", "marker_11"): ("high", "high"),
    ("SC-L1-D-CROSS", "same_source_one_stalled"): ("same", "one_stalled"),
    ("SC-L1-D-CROSS", "same_source_both_accepted"): ("same", "both_accepted"),
    ("SC-L1-D-CROSS", "distinct_source_control"): ("different", "one_stalled"),
    ("SC-MMIO-D-NORMAL", "read_data"): ("read_data", "immediate"),
    ("SC-MMIO-D-NORMAL", "read_after_stall"): ("read_data", "after_wait"),
    ("SC-MMIO-D-NORMAL", "write_ack"): ("write_ack", "immediate"),
    ("SC-MMIO-D-NORMAL", "write_after_stall"): ("write_ack", "after_wait"),
}

OUTCOMES = {
    scenario: {outcome: index for index, outcome in enumerate(plan.outcomes)}
    for scenario, plan in SCENARIOS.items()
    if plan.outcomes
}

# Preserve retired model tables before the current contract reuses public names.
_LEGACY_FAMILY_OBSERVATIONS = FAMILY_OBSERVATIONS
_LEGACY_CHECKPOINT_FAMILY = CHECKPOINT_FAMILY
_LEGACY_SCENARIOS = SCENARIOS
_LEGACY_CROSSES = CROSSES
_LEGACY_CROSS_OUTCOME_AXES = CROSS_OUTCOME_AXES
_LEGACY_OUTCOMES = OUTCOMES


def _legacy_scenario_names() -> dict[str, ScenarioCoverage]:
    """Expose retired scenario names only for migration self-checks."""
    return _LEGACY_SCENARIOS


def _legacy_coverage_definitions():
    """Build the retired auxiliary definitions retained for old tests."""
    points = {family: [] for family in _LEGACY_FAMILY_OBSERVATIONS}
    crosses = {family: [] for family in _LEGACY_FAMILY_OBSERVATIONS}
    for scenario, outcomes in _LEGACY_OUTCOMES.items():
        plan = _LEGACY_SCENARIOS[scenario]
        family = _LEGACY_CHECKPOINT_FAMILY[plan.checkpoint]
        observation = _LEGACY_FAMILY_OBSERVATIONS[family]
        description = f"{plan.checkpoint} {plan.requirement}: {observation}"
        points[family].append(CoverPointDef(
            scenario,
            {name: Bin.values(code) for name, code in outcomes.items()},
            iff=Iff.equals("scenario", scenario),
            description=description,
        ))
        if scenario in _LEGACY_CROSSES:
            name, _, axes, domains, pairs = _LEGACY_CROSSES[scenario]
            for axis, domain in zip(axes, domains, strict=True):
                points[family].append(CoverPointDef(
                    axis, {value: Bin.values(code) for code, value in enumerate(domain)},
                    iff=Iff.equals("cross", name), description=f"{scenario} {description}",
                ))
            crosses[family].append(CrossDef(
                name, axes, include=pairs, iff=Iff.equals("cross", name),
                description=f"{scenario} {description}",
            ))
    return {
        family: CoverGroupDef(
            family, tuple(family_points), crosses=tuple(crosses[family]),
            description=_LEGACY_FAMILY_OBSERVATIONS[family],
        )
        for family, family_points in points.items()
    }


class SamplePhase(str, Enum):
    BIND = "binding"
    RISE = "rise"
    POST_RISE = "post_rise"
    AUX_RISE = "aux_rise"


@dataclass(frozen=True)
class Observation:
    """A monitor snapshot or classified history from the current transaction.

    The monitor owns legality and identity resolution. The actual values belong
    to the indicated tap and phase. Only the checker knows what was compared.
    """
    scenario: str
    outcome: str
    cycle: int
    phase: SamplePhase
    tap: str
    axes: tuple[str, str] | None = None


class _LegacyCoverage:
    """Retired coverage kept local-only while old scaffolds are migrated."""

    def __init__(self, instance="coupled_l2", *, capture=True):
        self.groups = {
            family: definition.instantiate(f"{instance}.{family}", capture=capture)
            for family, definition in _legacy_coverage_definitions().items()
        }

    def sample(self, observation: Observation):
        """Record a qualified observation, with the monitor tap as provenance.

        The caller must supply a real monitor event with the contract's valid
        history. A comparison failure may still have a valid reached event.
        Unknown controls, offered-only stimulus and out-of-domain events must
        be handled by the monitor without calling this method.
        """
        scenario = observation.scenario
        if scenario not in _LEGACY_OUTCOMES or observation.outcome not in _LEGACY_OUTCOMES[scenario]:
            raise ValueError(f"Unknown or out-of-domain observation: {scenario}/{observation.outcome}")
        if observation.cycle < 0 or not observation.tap.strip():
            raise ValueError("Coverage requires a real observation cycle and named monitor tap")

        phases = {
            "SC-BIND": (SamplePhase.BIND,),
            "SC-DFT-PASSIVE": (SamplePhase.RISE, SamplePhase.AUX_RISE),
        }
        expected = phases.get(scenario, (SamplePhase.RISE,))
        post_rise = scenario == "SC-SAMPLE-IDLE" and observation.outcome == "post_rise_marker_change"
        if post_rise:
            expected = (SamplePhase.POST_RISE,)
        if not isinstance(observation.phase, SamplePhase) or observation.phase not in expected:
            raise ValueError(f"Unexpected phase for {scenario}/{observation.outcome}: {observation.phase}")

        frame = {"scenario": scenario, "cross": "", scenario: _LEGACY_OUTCOMES[scenario][observation.outcome]}
        cross = _LEGACY_CROSSES.get(scenario)
        directed_pair = _LEGACY_CROSS_OUTCOME_AXES.get((scenario, observation.outcome))
        if directed_pair is not None and observation.axes != directed_pair:
            raise ValueError(f"Missing or inconsistent observed axes: {scenario}/{observation.outcome}")
        if observation.axes is not None:
            if directed_pair is None or cross is None or observation.phase.value != cross[1]:
                raise ValueError(f"No applicable cross at {scenario}/{observation.phase}")
            name, _, axes, domains, pairs = cross
            if observation.axes not in pairs:
                raise ValueError(f"Combination outside the directed cross: {observation.axes}")
            frame["cross"] = name
            frame.update(
                (axis, domain.index(value))
                for axis, domain, value in zip(axes, domains, observation.axes, strict=True)
            )
        plan = _LEGACY_SCENARIOS[scenario]
        group = self.groups[_LEGACY_CHECKPOINT_FAMILY[plan.checkpoint]]
        return group.sample(frame, metadata={
            "cycle": observation.cycle, "phase": observation.phase.value, "tap": observation.tap,
        })


# SC-SAMPLE-IDLE binds to the existing native fixture's functional mode. The
# observer reads these actual pins at a stable edge; the independent timing and
# acceptance comparison belongs to the environment's checker.
QUIET_INPUTS = (
    *(f"auto_in_{lane}_{channel}_valid" for lane in range(4) for channel in "ace"),
    "auto_mmioBridge_mmio_in_a_valid",
    "io_dft_ram_aux_clk",
    "io_dft_ram_aux_ckbp",
    "auto_pf_recv_in_addr_valid",
    "auto_l3_pf_recv_in_addr_valid",
    "io_l2_tlb_req_resp_valid",
    "io_lcreditCHI_rx_linkactivereq",
    "io_lcreditCHI_tx_linkactiveack",
    "io_lcreditCHI_rxsactive",
    "io_lcreditCHI_syscoack",
    *(f"io_lcreditCHI_rx_{channel}_{suffix}"
      for channel in ("rsp", "dat", "snp") for suffix in ("flitpend", "flitv")),
    *(f"io_lcreditCHI_tx_{channel}_lcrdv" for channel in ("req", "rsp", "dat")),
)
READY_MARKERS = ("auto_in_0_b_ready", "auto_in_3_d_ready")


def sample_quiescent_edge(coverage, pins, cycle):
    """Classify the SC-SAMPLE-IDLE subset in an actual rising-edge snapshot."""
    fields = (*QUIET_INPUTS, *READY_MARKERS, "reset")
    levels = {name: pins[name] for name in fields}
    if any(level not in (0, 1) for level in levels.values()):
        raise ValueError("SC-SAMPLE-IDLE needs known binary controls")
    if any(levels[name] for name in QUIET_INPUTS):
        return False
    coverage.sample(Observation(
        "SC-SAMPLE-IDLE", "quiescent_reset" if levels["reset"] else "quiescent_released",
        cycle, SamplePhase.RISE, "clock:quiet_inputs",
    ))
    markers = tuple(int(levels[name]) for name in READY_MARKERS)
    coverage.sample(Observation(
        "SC-SAMPLE-IDLE", f"marker_{markers[0]}{markers[1]}",
        cycle, SamplePhase.RISE, "clock:ready_markers",
        tuple("high" if ready else "low" for ready in markers),
    ))
    return True


def sample_marker_change(coverage, rise_pins, post_rise_pins, cycle):
    """Record an observed marker change after the same rising-edge snapshot."""
    rise = tuple(rise_pins[name] for name in READY_MARKERS)
    later = tuple(post_rise_pins[name] for name in READY_MARKERS)
    if any(level not in (0, 1) for level in (*rise, *later)):
        raise ValueError("SC-SAMPLE-IDLE needs known binary controls")
    if rise != later:
        coverage.sample(Observation(
            "SC-SAMPLE-IDLE", "post_rise_marker_change",
            cycle, SamplePhase.POST_RISE, "clock:ready_markers",
        ))
        return True
    return False


# ---------------------------------------------------------------------------
# Current contract coverage model.
#
# The retired groups above stay capture=False compatibility shims while old
# scaffolds are migrated.  Formal collection comes only from the verified
# design/verification contracts below.  A bin is emitted only for a planned
# behavior_matrix row; gap, deferred and out-of-domain rows remain reviewable
# in GAP_ROWS and can never manufacture a functional hit.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MatrixRow:
    id: str
    scenario: str
    checkpoint: str
    outcome: str
    status: str
    reason: str = ""


@dataclass(frozen=True)
class ContractScenario:
    id: str
    requirement: str
    checkpoint: str
    status: str
    outcomes: tuple[str, ...]
    gaps: tuple[str, ...]
    reason: str = ""


def _load_yaml_contract(kind: str) -> dict:
    from suites.cache.l2 import ROOT as SUITE_ROOT
    root = SUITE_ROOT / "docs" / "spec"
    path = root / ("design" if kind == "design" else "verification") / "coupled_l2.md"
    text = path.read_text(encoding="utf-8")
    for block in re.findall(r"```yaml\n(.*?)\n```", text, re.DOTALL):
        parsed = yaml.safe_load(block)
        if isinstance(parsed, dict) and parsed.get("kind") == kind:
            return parsed
    raise RuntimeError(f"Missing {kind!r} YAML contract in {path}")


def _index_rows(rows: list[dict], key: str = "id") -> dict[str, dict]:
    indexed = {row[key]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate {key} in contract rows")
    return indexed


DESIGN_CONTRACT = _load_yaml_contract("design")
VERIFICATION_CONTRACT = _load_yaml_contract("verification")

BEHAVIOR_GROUPS = _index_rows(DESIGN_CONTRACT["behavior_groups"])
REQUIREMENTS = _index_rows(DESIGN_CONTRACT["requirements"])
CHECKPOINTS = _index_rows(DESIGN_CONTRACT["checkpoints"])
VERIFICATION_SCENARIOS = _index_rows(VERIFICATION_CONTRACT["scenarios"])
VERIFICATION_MATRIX = _index_rows(VERIFICATION_CONTRACT["behavior_matrix"])

_REQUIREMENT_FAMILY = {
    requirement: family
    for family, row in BEHAVIOR_GROUPS.items()
    for requirement in row["requirements"]
}
CHECKPOINT_FAMILY = {
    checkpoint: _REQUIREMENT_FAMILY[row["requirement"]]
    for checkpoint, row in CHECKPOINTS.items()
}
CHECKPOINT_REQUIREMENT = {
    checkpoint: row["requirement"] for checkpoint, row in CHECKPOINTS.items()
}

FORMAL_FAMILY_OBSERVATIONS = {
    family: (
        f"{row['behavior']}; requirements={', '.join(row['requirements'])}; "
        f"source={row['source']}; sampled from checked monitor snapshots"
    )
    for family, row in BEHAVIOR_GROUPS.items()
}

MATRIX_ROWS = {
    matrix_id: MatrixRow(
        id=matrix_id,
        scenario=row["scenario"],
        checkpoint=row["checkpoint"],
        outcome=row["outcome"],
        status=row["status"],
        reason=row.get("reason", ""),
    )
    for matrix_id, row in VERIFICATION_MATRIX.items()
}

_ROWS_BY_SCENARIO: dict[str, list[MatrixRow]] = defaultdict(list)
for _row in MATRIX_ROWS.values():
    _ROWS_BY_SCENARIO[_row.scenario].append(_row)

SCENARIOS: dict[str, ContractScenario] = {}
for _scenario_id, _row in VERIFICATION_SCENARIOS.items():
    _matrix_rows = _ROWS_BY_SCENARIO.get(_scenario_id, ())
    _checkpoints = {item.checkpoint for item in _matrix_rows}
    if len(_checkpoints) > 1:
        raise ValueError(f"Scenario {_scenario_id} maps to multiple checkpoints: {_checkpoints}")
    _checkpoint = next(iter(_checkpoints), "")
    _planned = tuple(item.id for item in _matrix_rows if item.status == "planned")
    _gaps = tuple(item.id for item in _matrix_rows if item.status != "planned")
    SCENARIOS[_scenario_id] = ContractScenario(
        id=_scenario_id,
        requirement=_row["requirement"],
        checkpoint=_checkpoint,
        status=_row["status"],
        outcomes=_planned,
        gaps=_gaps,
        reason=_row.get("reason", ""),
    )

GAP_ROWS = {
    matrix_id: row for matrix_id, row in MATRIX_ROWS.items() if row.status != "planned"
}

SAMPLING_CONTRACT = "coupled_l2.monitor-checked-matrix/v1"


def _validate_contract_model() -> None:
    requirement_families = set(BEHAVIOR_GROUPS)
    if set(FORMAL_FAMILY_OBSERVATIONS) != requirement_families:
        raise ValueError("Coverage groups do not match design behavior_groups")

    for checkpoint, row in CHECKPOINTS.items():
        requirement = row["requirement"]
        if requirement not in REQUIREMENTS:
            raise ValueError(f"{checkpoint} references unknown requirement {requirement}")
        if CHECKPOINT_FAMILY[checkpoint] not in BEHAVIOR_GROUPS:
            raise ValueError(f"{checkpoint} has no behavior group")
        if requirement not in BEHAVIOR_GROUPS[CHECKPOINT_FAMILY[checkpoint]]["requirements"]:
            raise ValueError(f"{checkpoint} is outside its behavior group")

    for scenario_id, scenario in VERIFICATION_SCENARIOS.items():
        plan = SCENARIOS[scenario_id]
        if plan.requirement != scenario["requirement"]:
            raise ValueError(f"{scenario_id} requirement mismatch")
        if plan.checkpoint not in CHECKPOINTS:
            raise ValueError(f"{scenario_id} has no valid checkpoint")
        if CHECKPOINT_REQUIREMENT[plan.checkpoint] != plan.requirement:
            raise ValueError(f"{scenario_id} checkpoint/requirement mismatch")
        if scenario["status"] == "active" and not plan.outcomes:
            raise ValueError(f"Active scenario {scenario_id} has no planned matrix row")
        if scenario["status"] != "active" and plan.outcomes:
            raise ValueError(f"Non-active scenario {scenario_id} has planned matrix rows")

    checkpoint_with_planned = {
        SCENARIOS[row.scenario].checkpoint
        for row in MATRIX_ROWS.values()
        if row.status == "planned"
    }
    missing = set(CHECKPOINTS) - checkpoint_with_planned
    if missing:
        raise ValueError(f"Checkpoints without planned traceability: {sorted(missing)}")


_validate_contract_model()


def coverage_definitions() -> dict[str, CoverGroupDef]:
    """Return one formal definition for each design behavior group."""
    points: dict[str, list[CoverPointDef]] = {
        family: [] for family in FORMAL_FAMILY_OBSERVATIONS
    }
    for scenario_id, plan in SCENARIOS.items():
        if not plan.outcomes:
            continue
        family = CHECKPOINT_FAMILY[plan.checkpoint]
        observation = CHECKPOINTS[plan.checkpoint]["observation"]
        description = (
            f"[{plan.checkpoint}] {observation} "
            f"Scenario {scenario_id}; each positive bin is a planned behavior_matrix "
            "row observed on a concrete checked monitor tap."
        )
        points[family].append(
            CoverPointDef(
                scenario_id,
                {matrix_id: Bin.values(matrix_id) for matrix_id in plan.outcomes},
                source="outcome",
                iff=Iff.equals("scenario", scenario_id),
                goal=100.0,
                description=description,
            )
        )

    return {
        family: CoverGroupDef(
            family,
            tuple(points[family]),
            crosses=(),
            goal=100.0,
            description=FORMAL_FAMILY_OBSERVATIONS[family],
        )
        for family in FORMAL_FAMILY_OBSERVATIONS
    }


FORMAL_GROUPS = coverage_definitions()


class CoupledL2Coverage:
    """Formal contract coverage plus local-only legacy compatibility groups."""

    def __init__(self, instance: str = "coupled_l2", *, capture: bool = True):
        self.formal_groups = {
            family: definition.instantiate(
                f"{instance}.{family}",
                capture=capture,
                contract=SAMPLING_CONTRACT,
            )
            for family, definition in FORMAL_GROUPS.items()
        }
        self._legacy = _LegacyCoverage(instance, capture=False)
        self.auxiliary_groups = self._legacy.groups
        self.groups = {**self.formal_groups, **self.auxiliary_groups}

    def sample(self, observation: Observation):
        """Record a retired auxiliary observation without formal credit."""
        return self._legacy.sample(observation)

    def sample_matrix(
        self,
        matrix_id: str,
        *,
        cycle: int,
        tap: str,
        metadata: Mapping[str, object] | None = None,
    ):
        """Record one planned matrix row after its checker observed the snapshot.

        ``tap`` must name the monitor signal or transaction field used by the
        checker.  Calling this before a real DUT observation, for an unplanned
        row, or without provenance is rejected instead of creating a false hit.
        """
        if matrix_id not in MATRIX_ROWS:
            raise ValueError(f"Unknown behavior_matrix id: {matrix_id}")
        row = MATRIX_ROWS[matrix_id]
        if row.status != "planned":
            raise ValueError(
                f"Behavior matrix row {matrix_id} is {row.status}, not a formal coverage bin"
            )
        if not isinstance(cycle, int) or cycle < 0:
            raise ValueError("Coverage requires a non-negative observed cycle")
        if not isinstance(tap, str) or not tap.strip():
            raise ValueError("Coverage requires a concrete monitor tap")

        plan = SCENARIOS[row.scenario]
        family = CHECKPOINT_FAMILY[row.checkpoint]
        sample_metadata = {
            "cycle": cycle,
            "tap": tap,
            "checkpoint": row.checkpoint,
            "requirement": plan.requirement,
            "matrix_id": matrix_id,
            "scenario": row.scenario,
        }
        if metadata:
            sample_metadata.update(metadata)
        return self.formal_groups[family].sample(
            {"scenario": row.scenario, "outcome": matrix_id},
            metadata=sample_metadata,
        )

    def traceability_summary(self) -> dict[str, int]:
        """Return the checked formal model size used by self-tests and reviews."""
        return {
            "behavior_groups": len(BEHAVIOR_GROUPS),
            "requirements": len(REQUIREMENTS),
            "checkpoints": len(CHECKPOINTS),
            "scenarios": len(SCENARIOS),
            "matrix_rows": len(MATRIX_ROWS),
            "planned_rows": sum(row.status == "planned" for row in MATRIX_ROWS.values()),
            "gap_rows": len(GAP_ROWS),
            "formal_points": sum(len(plan.outcomes) > 0 for plan in SCENARIOS.values()),
        }
