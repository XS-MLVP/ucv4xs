"""Functional coverage model for the DCacheWrapper Toffee unit test.

This module is the single coverage definition point for the registered project.
The definitions follow the source contract in
ut_project/docs/spec/design/DCacheWrapper.md (behavior_groups G-*,
requirements R-*, checkpoints C-*) and the scenario matrix in
ut_project/docs/spec/verification/DCacheWrapper.md (scenarios S-*).

Each formal CoverGroupDef maps to one design behavior group and keeps the exact
requirement, checkpoint and scenario identifiers in its description and cover
point descriptions. A bin is only sampled by the consumption path after the
corresponding independent comparison or static pairing has been performed; bin
hits alone are not verification credit.

Sampling paths:
- Static structural groups and transaction groups use CoverGroup.sample(record)
  from the same comparison/check path that computed the record (monitor or
  static checker).
- G-RESET-IDLE binds direct public wrapper level pins on RisingEdge(clock) and
  is passed to Execution(backend, coverage=[group]).
- The auxiliary capture=False group AUX-SELFTEST is used for local coverage
  model self-checks and is never part of formal functional coverage credit.

Goal, weight, ignore and cross policy:
- Every formal group and point keeps the default goal=100.0 and weight=1; no
  bin is deleted, ignored or lowered to obtain a green result.
- Crosses are limited to explicitly included legal high-risk combinations
  (load scenario/outcome, store-atomic-CMO operation/backpressure,
  probe/victim channel, dual-channel stage, interface port group/direction).
  Non-included or illegal combinations are not silently counted as covered.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from toffee import (
    Bin,
    CrossDef,
    CoverGroup,
    CoverGroupDef,
    CoverPointDef,
    Execution,
    RisingEdge,
)


BEHAVIOR_GROUP_IDS = (
    "G-PORTMAP",
    "G-BASELINE-CONFLICT",
    "G-ADDR-DOMAIN",
    "G-RENAME-SPEC",
    "G-LOAD",
    "G-STORE-ATOMIC-CMO",
    "G-PROBE-EVICT",
    "G-ERROR",
    "G-DUAL-CHANNEL",
    "G-PREFETCH",
    "G-LSU-SIDEBAND",
    "G-PERF",
    "G-RESET-IDLE",
    "G-IFACE",
)

CHECKPOINT_IDS = (
    "C-PORTMAP-EXTERNAL",
    "C-PORTMAP-INSTANCE",
    "C-BASELINE-CONFLICT",
    "C-ADDR-DOMAIN",
    "C-RENAME-SPEC",
    "C-LOAD-HIT",
    "C-LOAD-MISS-REFILL",
    "C-STORE-PATH",
    "C-ATOMIC-PATH",
    "C-CMO-PATH",
    "C-PROBE-ACK",
    "C-VICTIM-EVICT",
    "C-ERROR-PROP",
    "C-DUAL-CHANNEL",
    "C-PREFETCH-HINT",
    "C-WFI-PATH",
    "C-LSU-FORWARD",
    "C-LSU-EVENT",
    "C-PERF-LATENCY",
    "C-RESET-SCRUB-IDLE",
    "C-CLOCK-RESET",
    "C-BORE-SRAM",
)

SCENARIO_IDS = (
    "S-PORTMAP-EXT",
    "S-PORTMAP-INST",
    "S-BASELINE-CONFLICT",
    "S-ADDR-DOMAIN",
    "S-RENAME-SPEC",
    "S-LOAD-HIT-SINGLE",
    "S-LOAD-HIT-PARALLEL",
    "S-LOAD-HIT-PARTIAL-MASK",
    "S-LOAD-MISS-REFILL",
    "S-LOAD-REFILL-BACKPRESSURE",
    "S-STORE-HIT",
    "S-STORE-MISS-REPLAY",
    "S-STORE-MERGE-PARTIAL",
    "S-ATOMIC-HIT",
    "S-ATOMIC-MISS-REFILL",
    "S-CMO-NORMAL",
    "S-CMO-DENIED-CORRUPT",
    "S-PROBE-HIT",
    "S-PROBE-MISS",
    "S-VICTIM-DIRTY-EVICT",
    "S-VICTIM-CLEAN-EVICT",
    "S-VICTIM-RELEASE-BLOCKED",
    "S-ERROR-DENIED",
    "S-ERROR-CORRUPT",
    "S-DUAL-CH0",
    "S-DUAL-CH1",
    "S-OOD-THIRD-CHANNEL",
    "S-PREFETCH-REQ",
    "S-PREFETCH-HINT-LEVEL",
    "S-WFI-PATH",
    "S-LSU-FORWARD",
    "S-LSU-EVENT",
    "S-PERF-STRUCT",
    "S-PERF-DYNAMIC",
    "S-RESET-IDLE",
    "S-RESET-SCRUB-FIRST-LOAD",
    "S-CLOCK-RESET",
    "S-BORE-SRAM-STRUCT",
    "S-BORE-SRAM-DYNAMIC",
)

BEHAVIOR_GROUP_TRACEABILITY = {
    "G-PORTMAP": {
        "requirements": ("R-PORTMAP-EXTERNAL", "R-PORTMAP-INSTANCE"),
        "checkpoints": ("C-PORTMAP-EXTERNAL", "C-PORTMAP-INSTANCE"),
        "scenarios": ("S-PORTMAP-EXT", "S-PORTMAP-INST"),
        "sampling": "sample_portmap",
    },
    "G-BASELINE-CONFLICT": {
        "requirements": ("R-BASELINE-CONFLICT",),
        "checkpoints": ("C-BASELINE-CONFLICT",),
        "scenarios": ("S-BASELINE-CONFLICT",),
        "sampling": "sample_baseline_conflict",
    },
    "G-ADDR-DOMAIN": {
        "requirements": ("R-ADDR-DOMAIN",),
        "checkpoints": ("C-ADDR-DOMAIN",),
        "scenarios": ("S-ADDR-DOMAIN",),
        "sampling": "sample_addr_domain",
    },
    "G-RENAME-SPEC": {
        "requirements": ("R-RENAME-SPEC",),
        "checkpoints": ("C-RENAME-SPEC",),
        "scenarios": ("S-RENAME-SPEC",),
        "sampling": "sample_rename_spec",
    },
    "G-LOAD": {
        "requirements": ("R-LOAD-HIT", "R-LOAD-MISS-REFILL"),
        "checkpoints": ("C-LOAD-HIT", "C-LOAD-MISS-REFILL"),
        "scenarios": (
            "S-LOAD-HIT-SINGLE",
            "S-LOAD-HIT-PARALLEL",
            "S-LOAD-HIT-PARTIAL-MASK",
            "S-LOAD-MISS-REFILL",
            "S-LOAD-REFILL-BACKPRESSURE",
        ),
        "sampling": "sample_load",
    },
    "G-STORE-ATOMIC-CMO": {
        "requirements": ("R-STORE-PATH", "R-ATOMIC-PATH", "R-CMO-PATH"),
        "checkpoints": ("C-STORE-PATH", "C-ATOMIC-PATH", "C-CMO-PATH"),
        "scenarios": (
            "S-STORE-HIT",
            "S-STORE-MISS-REPLAY",
            "S-STORE-MERGE-PARTIAL",
            "S-ATOMIC-HIT",
            "S-ATOMIC-MISS-REFILL",
            "S-CMO-NORMAL",
            "S-CMO-DENIED-CORRUPT",
        ),
        "sampling": "sample_store_atomic_cmo",
    },
    "G-PROBE-EVICT": {
        "requirements": ("R-PROBE-ACK", "R-VICTIM-EVICT"),
        "checkpoints": ("C-PROBE-ACK", "C-VICTIM-EVICT"),
        "scenarios": (
            "S-PROBE-HIT",
            "S-PROBE-MISS",
            "S-VICTIM-DIRTY-EVICT",
            "S-VICTIM-CLEAN-EVICT",
            "S-VICTIM-RELEASE-BLOCKED",
        ),
        "sampling": "sample_probe_evict",
    },
    "G-ERROR": {
        "requirements": ("R-ERROR-PROP",),
        "checkpoints": ("C-ERROR-PROP",),
        "scenarios": ("S-ERROR-DENIED", "S-ERROR-CORRUPT"),
        "sampling": "sample_error_prop",
    },
    "G-DUAL-CHANNEL": {
        "requirements": ("R-DUAL-CHANNEL",),
        "checkpoints": ("C-DUAL-CHANNEL",),
        "scenarios": ("S-DUAL-CH0", "S-DUAL-CH1", "S-OOD-THIRD-CHANNEL"),
        "sampling": "sample_dual_channel",
    },
    "G-PREFETCH": {
        "requirements": ("R-PREFETCH-HINT", "R-WFI-PATH"),
        "checkpoints": ("C-PREFETCH-HINT", "C-WFI-PATH"),
        "scenarios": ("S-PREFETCH-REQ", "S-PREFETCH-HINT-LEVEL", "S-WFI-PATH"),
        "sampling": "sample_prefetch_wfi",
    },
    "G-LSU-SIDEBAND": {
        "requirements": ("R-LSU-FORWARD", "R-LSU-EVENT"),
        "checkpoints": ("C-LSU-FORWARD", "C-LSU-EVENT"),
        "scenarios": ("S-LSU-FORWARD", "S-LSU-EVENT"),
        "sampling": "sample_lsu_sideband",
    },
    "G-PERF": {
        "requirements": ("R-PERF-LATENCY",),
        "checkpoints": ("C-PERF-LATENCY",),
        "scenarios": ("S-PERF-STRUCT", "S-PERF-DYNAMIC"),
        "sampling": "sample_perf",
    },
    "G-RESET-IDLE": {
        "requirements": ("R-RESET-SCRUB-IDLE",),
        "checkpoints": ("C-RESET-SCRUB-IDLE",),
        "scenarios": ("S-RESET-IDLE", "S-RESET-SCRUB-FIRST-LOAD"),
        "sampling": "reset_idle_execution",
    },
    "G-IFACE": {
        "requirements": ("R-CLOCK-RESET", "R-BORE-SRAM"),
        "checkpoints": ("C-CLOCK-RESET", "C-BORE-SRAM"),
        "scenarios": ("S-CLOCK-RESET", "S-BORE-SRAM-STRUCT", "S-BORE-SRAM-DYNAMIC"),
        "sampling": "sample_iface",
    },
}


def _sample_complete(group: CoverGroup, fields: Mapping[str, Any], required: Sequence[str]) -> Any:
    """Sample a full record only when every cover point source is present."""
    missing = [name for name in required if name not in fields]
    if missing:
        raise ValueError(f"{group.instance} sample is missing required fields: {missing}")
    return group.sample(dict(fields))


def _levels() -> dict[str, Any]:
    return {"low": Bin.values(0), "high": Bin.values(1)}


def _classify_byte_mask(mask: int, width: int) -> str:
    """Classify a legal nonzero byte mask into structural boundary classes."""
    max_mask = (1 << width) - 1
    mask = int(mask) & max_mask
    if mask == 0:
        raise ValueError("legal byte mask must be nonzero")
    if mask == max_mask:
        return "mask_all_ones"
    if mask == 1:
        return "mask_first_byte"
    if mask == (1 << (width - 1)):
        return "mask_last_byte"
    if mask.bit_count() == 1:
        return "mask_single_byte"
    half = width // 2
    low_half = mask & ((1 << half) - 1)
    high_half = mask >> half
    if low_half and high_half:
        return "mask_cross_word"
    return "mask_multi_byte"


def classify_load_mask(mask: int) -> str:
    """Classify a 16-bit load byte mask (128-bit response, 16 byte lanes)."""
    return _classify_byte_mask(mask, 16)


def classify_store_mask(mask: int) -> str:
    """Classify a 64-bit store byte mask (512-bit data, 64 byte lanes)."""
    return _classify_byte_mask(mask, 64)


def classify_atomic_mask(mask: int) -> str:
    """Classify a 16-bit atomic byte mask (128-bit data, 16 byte lanes)."""
    return _classify_byte_mask(mask, 16)


PORTMAP = CoverGroupDef(
    "G-PORTMAP",
    (
        CoverPointDef(
            "port_category",
            {
                name: Bin.values(name)
                for name in (
                    "clock_reset",
                    "lsu_load",
                    "lsu_store",
                    "lsu_atomics",
                    "lsu_forward",
                    "lsu_forward_mshr",
                    "lsu_forward_mshr_stdata",
                    "lsu_wakeup",
                    "lsu_release",
                    "lsu_l1miss_mshr_empty",
                    "cmo",
                    "error",
                    "hint_pf_wfi",
                    "prefetch",
                    "pf_ctrl",
                    "sms_agt_evict",
                    "l2_channel_0",
                    "l2_channel_1",
                    "spec_fabric_candidate",
                    "spec_fabric_resolve",
                    "perf",
                    "bore_children_bd",
                    "sig_from_srams",
                )
            },
            description=(
                "C-PORTMAP-EXTERNAL / C-PORTMAP-INSTANCE; S-PORTMAP-EXT / "
                "S-PORTMAP-INST: observed wrapper port group category after the "
                "independent static port/connection parser confirms its pairing "
                "and direction/width."
            ),
        ),
        CoverPointDef(
            "external_direction",
            {
                "input": Bin.values("input"),
                "output": Bin.values("output"),
                "total": Bin.values("total"),
            },
            description=(
                "C-PORTMAP-EXTERNAL; S-PORTMAP-EXT: wrapper external port "
                "direction counts 437 input, 420 output, 857 total after "
                "independent port text parsing."
            ),
        ),
        CoverPointDef(
            "connection_class",
            {
                "identity": Bin.values("identity"),
                "rename": Bin.values("rename"),
                "perf_wire": Bin.values("perf_wire"),
            },
            description=(
                "C-PORTMAP-INSTANCE; S-PORTMAP-INST: DCache instance connection "
                "classes 779 identity, 36 rename, 42 perf internal wire."
            ),
        ),
        CoverPointDef(
            "structural_invariant",
            {
                "no_duplicate": Bin.values("no_duplicate"),
                "no_dangling": Bin.values("no_dangling"),
            },
            description=(
                "C-PORTMAP-INSTANCE; S-PORTMAP-INST: zero duplicate and zero "
                "dangling instance connections confirmed by static pairing."
            ),
        ),
        CoverPointDef(
            "rename_pair",
            {
                "candidate_0": Bin.values("candidate_0"),
                "candidate_1": Bin.values("candidate_1"),
                "candidate_2": Bin.values("candidate_2"),
                "resolve_0": Bin.values("resolve_0"),
                "resolve_1": Bin.values("resolve_1"),
                "resolve_2": Bin.values("resolve_2"),
            },
            description=(
                "C-PORTMAP-EXTERNAL / C-PORTMAP-INSTANCE; S-PORTMAP-EXT / "
                "S-PORTMAP-INST: each of the six spec fabric rename pairs is "
                "paired once between wrapper and DCache instance port lists."
            ),
        ),
    ),
    description=(
        "Behavior group G-PORTMAP. Requirements R-PORTMAP-EXTERNAL, "
        "R-PORTMAP-INSTANCE. Checkpoints C-PORTMAP-EXTERNAL, "
        "C-PORTMAP-INSTANCE. Scenarios S-PORTMAP-EXT, S-PORTMAP-INST. "
        "Sampling path: static port/connection comparison calls "
        "sample_portmap() with the paired counts."
    ),
)

BASELINE_CONFLICT = CoverGroupDef(
    "G-BASELINE-CONFLICT",
    (
        CoverPointDef(
            "difference_item",
            {
                "port_count_861_vs_857": Bin.values("port_count_861_vs_857"),
                "rename_53_vs_36": Bin.values("rename_53_vs_36"),
                "committed_inputs_absent": Bin.values("committed_inputs_absent"),
                "cache_ctrl_absent": Bin.values("cache_ctrl_absent"),
                "bore_sram_302_added": Bin.values("bore_sram_302_added"),
            },
            description=(
                "C-BASELINE-CONFLICT; S-BASELINE-CONFLICT: each documented "
                "861-port / 53-rename / cacheCtrlOpt / committed-input / "
                "302-bore difference item recorded against current RTL. This "
                "group records differences only and grants no verification credit."
            ),
        ),
        CoverPointDef(
            "evidence_source",
            {
                "existing_analysis_documents": Bin.values("existing_analysis_documents"),
                "current_rtl_measurement": Bin.values("current_rtl_measurement"),
            },
            description=(
                "C-BASELINE-CONFLICT; S-BASELINE-CONFLICT: comparison uses both "
                "the existing analysis documents and a fresh current RTL measurement."
            ),
        ),
    ),
    description=(
        "Behavior group G-BASELINE-CONFLICT. Requirement R-BASELINE-CONFLICT. "
        "Checkpoint C-BASELINE-CONFLICT. Scenario S-BASELINE-CONFLICT. "
        "Sampling path: version comparison calls sample_baseline_conflict() "
        "with recorded difference items; open owner confirmation remains open."
    ),
)

ADDR_DOMAIN = CoverGroupDef(
    "G-ADDR-DOMAIN",
    (
        CoverPointDef(
            "request_kind",
            {
                "lsu_load": Bin.values("lsu_load"),
                "lsu_store": Bin.values("lsu_store"),
                "lsu_atomics": Bin.values("lsu_atomics"),
                "prefetch": Bin.values("prefetch"),
                "spec_candidate": Bin.values("spec_candidate"),
            },
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: request family whose 50-bit "
                "vaddr / 48-bit paddr domain was observed with the L2 A fields."
            ),
        ),
        CoverPointDef(
            "vaddr_low6",
            {
                "aligned": Bin.values(0),
                "nonzero_offset": Bin.range(1, 63),
            },
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: low 6-bit offset class of the "
                "50-bit vaddr (aligned versus nonzero offset)."
            ),
        ),
        CoverPointDef(
            "vaddr_high_bit",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: high bit vaddr[49] boundary "
                "class observed without truncation."
            ),
        ),
        CoverPointDef(
            "paddr_high_bit",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: high bit paddr[47] boundary "
                "class observed in the 48-bit physical domain."
            ),
        ),
        CoverPointDef(
            "user_vaddr_relation",
            {"vaddr_49_6_match": Bin.values("vaddr_49_6_match")},
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: same-cycle L2 A user_vaddr "
                "equals independent vaddr[49:6] arithmetic after comparison."
            ),
        ),
        CoverPointDef(
            "user_alias",
            {"alias_zero": Bin.values(0), "alias_nonzero": Bin.range(1, 3)},
            description=(
                "C-ADDR-DOMAIN; S-ADDR-DOMAIN: 2-bit user_alias observed "
                "class (zero versus nonzero); semantic meaning remains open."
            ),
        ),
    ),
    description=(
        "Behavior group G-ADDR-DOMAIN. Requirement R-ADDR-DOMAIN. Checkpoint "
        "C-ADDR-DOMAIN. Scenario S-ADDR-DOMAIN. Sampling path: same-cycle "
        "request/A-channel comparison calls sample_addr_domain(); owner "
        "protocol semantics for user_vaddr/user_alias/paddr stay open."
    ),
)

RENAME_SPEC = CoverGroupDef(
    "G-RENAME-SPEC",
    (
        CoverPointDef(
            "window_kind",
            {
                "idle": Bin.values("idle"),
                "candidate_valid": Bin.values("candidate_valid"),
                "resolve_valid": Bin.values("resolve_valid"),
            },
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: speculative fabric window class "
                "idle / candidate / resolve observed on same-cycle snapshots."
            ),
        ),
        CoverPointDef(
            "candidate_index",
            {
                "none": Bin.values(-1),
                "candidate_0": Bin.values(0),
                "candidate_1": Bin.values(1),
                "candidate_2": Bin.values(2),
            },
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: candidate port group 0..2 "
                "paired with its renamed DCache instance port."
            ),
        ),
        CoverPointDef(
            "candidate_handshake",
            {
                "idle": Bin.values("idle"),
                "ready_low_hold": Bin.values("ready_low_hold"),
                "accepted": Bin.values("accepted"),
            },
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: candidate valid/ready behavior "
                "class (idle, ready low payload hold, valid+ready accepted)."
            ),
        ),
        CoverPointDef(
            "resolve_index",
            {
                "none": Bin.values(-1),
                "resolve_0": Bin.values(0),
                "resolve_1": Bin.values(1),
                "resolve_2": Bin.values(2),
            },
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: resolve output port group 0..2 "
                "observed without a ready input."
            ),
        ),
        CoverPointDef(
            "payload_field",
            {
                "none": Bin.values("none"),
                "candidate_vaddr": Bin.values("candidate_vaddr"),
                "candidate_paddr": Bin.values("candidate_paddr"),
                "candidate_grow": Bin.values("candidate_grow"),
                "candidate_id": Bin.values("candidate_id"),
                "candidate_alias": Bin.values("candidate_alias"),
                "candidate_prefetch": Bin.values("candidate_prefetch"),
                "candidate_channel": Bin.values("candidate_channel"),
                "resolve_id": Bin.values("resolve_id"),
                "resolve_commit": Bin.values("resolve_commit"),
            },
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: each renamed payload field is "
                "compared for same-cycle direct pass-through before sampling."
            ),
        ),
        CoverPointDef(
            "timing_relation",
            {"same_cycle_passthrough": Bin.values("same_cycle_passthrough")},
            description=(
                "C-RENAME-SPEC; S-RENAME-SPEC: no extra register or rewrite "
                "between wrapper ports and DCache instance renamed ports."
            ),
        ),
    ),
    description=(
        "Behavior group G-RENAME-SPEC. Requirement R-RENAME-SPEC. Checkpoint "
        "C-RENAME-SPEC. Scenario S-RENAME-SPEC. Sampling path: same-cycle "
        "monitor snapshot comparison calls sample_rename_spec(); idle values, "
        "candidate handshake and resolve semantics remain owner-open."
    ),
)


def sample_portmap(
    group: CoverGroup,
    *,
    port_category: str,
    external_direction: str,
    connection_class: str,
    structural_invariant: str,
    rename_pair: str,
) -> Any:
    """Sample one complete G-PORTMAP record after static pairing succeeded."""
    return _sample_complete(
        group,
        {
            "port_category": port_category,
            "external_direction": external_direction,
            "connection_class": connection_class,
            "structural_invariant": structural_invariant,
            "rename_pair": rename_pair,
        },
        ("port_category", "external_direction", "connection_class",
         "structural_invariant", "rename_pair"),
    )


def sample_baseline_conflict(
    group: CoverGroup,
    *,
    difference_item: str,
    evidence_source: str,
) -> Any:
    """Sample one recorded G-BASELINE-CONFLICT difference item."""
    return _sample_complete(
        group,
        {"difference_item": difference_item, "evidence_source": evidence_source},
        ("difference_item", "evidence_source"),
    )


def sample_addr_domain(
    group: CoverGroup,
    *,
    request_kind: str,
    vaddr: int,
    paddr: int,
    user_vaddr: int,
    user_alias: int,
) -> Any:
    """Sample G-ADDR-DOMAIN only after independent field comparison passes."""
    vaddr = int(vaddr) & ((1 << 50) - 1)
    paddr = int(paddr) & ((1 << 48) - 1)
    expected_user_vaddr = (vaddr >> 6) & ((1 << 44) - 1)
    if int(user_vaddr) != expected_user_vaddr:
        raise ValueError("user_vaddr does not match independent vaddr[49:6] arithmetic")
    record = {
        "request_kind": request_kind,
        "vaddr_low6": vaddr & 0x3F,
        "vaddr_high_bit": (vaddr >> 49) & 1,
        "paddr_high_bit": (paddr >> 47) & 1,
        "user_vaddr_relation": "vaddr_49_6_match",
        "user_alias": int(user_alias) & 0x3,
    }
    return _sample_complete(group, record, tuple(record))


def sample_rename_spec(
    group: CoverGroup,
    *,
    window_kind: str,
    candidate_index: int = -1,
    candidate_handshake: str = "idle",
    resolve_index: int = -1,
    payload_field: str = "none",
    timing_relation: str = "same_cycle_passthrough",
) -> Any:
    """Sample one G-RENAME-SPEC snapshot after same-cycle comparison passes."""
    record = {
        "window_kind": window_kind,
        "candidate_index": candidate_index,
        "candidate_handshake": candidate_handshake,
        "resolve_index": resolve_index,
        "payload_field": payload_field,
        "timing_relation": timing_relation,
    }
    return _sample_complete(group, record, tuple(record))


LOAD = CoverGroupDef(
    "G-LOAD",
    (
        CoverPointDef(
            "request_class",
            {
                "hit_single": Bin.values("hit_single"),
                "hit_parallel_3lane": Bin.values("hit_parallel_3lane"),
                "hit_partial_mask": Bin.values("hit_partial_mask"),
                "miss_cold_refill": Bin.values("miss_cold_refill"),
                "miss_refill_backpressure": Bin.values("miss_refill_backpressure"),
            },
            description=(
                "C-LOAD-HIT / C-LOAD-MISS-REFILL; S-LOAD-HIT-SINGLE, "
                "S-LOAD-HIT-PARALLEL, S-LOAD-HIT-PARTIAL-MASK, "
                "S-LOAD-MISS-REFILL, S-LOAD-REFILL-BACKPRESSURE: accepted load "
                "transaction class observed after independent row model comparison."
            ),
        ),
        CoverPointDef(
            "lane",
            {
                "lane_0": Bin.values(0),
                "lane_1": Bin.values(1),
                "lane_2": Bin.values(2),
            },
            description=(
                "C-LOAD-HIT; S-LOAD-HIT-SINGLE / S-LOAD-HIT-PARALLEL / "
                "S-LOAD-HIT-PARTIAL-MASK: load lane 0, 1 or 2 that accepted the "
                "request and returned its identity-matched response."
            ),
        ),
        CoverPointDef(
            "mask_pattern",
            {
                "mask_all_ones": Bin.values("mask_all_ones"),
                "mask_single_byte": Bin.values("mask_single_byte"),
                "mask_first_byte": Bin.values("mask_first_byte"),
                "mask_last_byte": Bin.values("mask_last_byte"),
                "mask_cross_word": Bin.values("mask_cross_word"),
                "mask_multi_byte": Bin.values("mask_multi_byte"),
            },
            description=(
                "C-LOAD-HIT; S-LOAD-HIT-PARTIAL-MASK: legal 16-bit load byte "
                "mask structural class."
            ),
        ),
        CoverPointDef(
            "response_class",
            {
                "hit_response": Bin.values("hit_response"),
                "miss_refill_replay_response": Bin.values("miss_refill_replay_response"),
                "refill_backpressure_a_not_ready": Bin.values("refill_backpressure_a_not_ready"),
                "refill_backpressure_d_wait": Bin.values("refill_backpressure_d_wait"),
            },
            description=(
                "C-LOAD-HIT / C-LOAD-MISS-REFILL; S-LOAD-HIT-SINGLE, "
                "S-LOAD-MISS-REFILL, S-LOAD-REFILL-BACKPRESSURE: response or "
                "backpressure phase classified on the real A/D and load resp handshakes."
            ),
        ),
        CoverPointDef(
            "checked_field",
            {
                "none": Bin.values("none"),
                "lqidx": Bin.values("lqidx"),
                "mshr_id": Bin.values("mshr_id"),
                "handled": Bin.values("handled"),
                "meta": Bin.values("meta"),
                "error_bits": Bin.values("error_bits"),
            },
            description=(
                "C-LOAD-HIT / C-LOAD-MISS-REFILL; S-LOAD-HIT-SINGLE, "
                "S-LOAD-HIT-PARALLEL, S-LOAD-MISS-REFILL: response field "
                "compared against the independent model before sampling."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "load_scenario_outcome",
            ("request_class", "response_class"),
            include=(
                ("hit_single", "hit_response"),
                ("hit_parallel_3lane", "hit_response"),
                ("hit_partial_mask", "hit_response"),
                ("miss_cold_refill", "miss_refill_replay_response"),
                ("miss_cold_refill", "refill_backpressure_a_not_ready"),
                ("miss_cold_refill", "refill_backpressure_d_wait"),
                ("miss_refill_backpressure", "refill_backpressure_a_not_ready"),
                ("miss_refill_backpressure", "refill_backpressure_d_wait"),
            ),
            description=(
                "Required load scenario/outcome crosses: C-LOAD-HIT, "
                "C-LOAD-MISS-REFILL; S-LOAD-HIT-SINGLE, S-LOAD-HIT-PARALLEL, "
                "S-LOAD-HIT-PARTIAL-MASK, S-LOAD-MISS-REFILL, "
                "S-LOAD-REFILL-BACKPRESSURE. Requires each request class to "
                "reach its specified response/backpressure domain."
            ),
        ),
    ),
    description=(
        "Behavior group G-LOAD. Requirements R-LOAD-HIT, R-LOAD-MISS-REFILL. "
        "Checkpoints C-LOAD-HIT, C-LOAD-MISS-REFILL. Scenarios "
        "S-LOAD-HIT-SINGLE, S-LOAD-HIT-PARALLEL, S-LOAD-HIT-PARTIAL-MASK, "
        "S-LOAD-MISS-REFILL, S-LOAD-REFILL-BACKPRESSURE. Sampling path: load "
        "monitor/checker calls sample_load() from the same comparison path "
        "after identity-matched independent row-model comparison."
    ),
)


def sample_load(
    group: CoverGroup,
    *,
    request_class: str,
    lane: int,
    mask: int,
    response_class: str,
    checked_fields: Sequence[str] = (),
) -> Any:
    """Sample a G-LOAD record after the independent load comparison succeeded."""
    fields = tuple(dict.fromkeys(checked_fields)) or ("none",)
    for checked_field in fields:
        record = {
            "request_class": request_class,
            "lane": int(lane),
            "mask_pattern": classify_load_mask(mask),
            "response_class": response_class,
            "checked_field": checked_field,
        }
        _sample_complete(group, record, tuple(record))
    return None


STORE_ATOMIC_CMO = CoverGroupDef(
    "G-STORE-ATOMIC-CMO",
    (
        CoverPointDef(
            "operation_kind",
            {
                "store_hit": Bin.values("store_hit"),
                "store_miss_replay": Bin.values("store_miss_replay"),
                "store_merge_partial": Bin.values("store_merge_partial"),
                "atomic_hit": Bin.values("atomic_hit"),
                "atomic_miss_refill": Bin.values("atomic_miss_refill"),
                "cmo_normal": Bin.values("cmo_normal"),
                "cmo_denied": Bin.values("cmo_denied"),
                "cmo_corrupt": Bin.values("cmo_corrupt"),
            },
            description=(
                "C-STORE-PATH / C-ATOMIC-PATH / C-CMO-PATH; S-STORE-HIT, "
                "S-STORE-MISS-REPLAY, S-STORE-MERGE-PARTIAL, S-ATOMIC-HIT, "
                "S-ATOMIC-MISS-REFILL, S-CMO-NORMAL, S-CMO-DENIED-CORRUPT: "
                "accepted store/atomic/CMO operation class and result domain."
            ),
        ),
        CoverPointDef(
            "store_mask_pattern",
            {
                "mask_all_ones": Bin.values("mask_all_ones"),
                "mask_single_byte": Bin.values("mask_single_byte"),
                "mask_first_byte": Bin.values("mask_first_byte"),
                "mask_last_byte": Bin.values("mask_last_byte"),
                "mask_cross_word": Bin.values("mask_cross_word"),
                "mask_multi_byte": Bin.values("mask_multi_byte"),
                "not_applicable": Bin.values("not_applicable"),
            },
            description=(
                "C-STORE-PATH; S-STORE-HIT, S-STORE-MERGE-PARTIAL: legal "
                "64-bit store byte mask structural class observed on store requests."
            ),
        ),
        CoverPointDef(
            "atomic_word_idx",
            {
                "not_applicable": Bin.values(-1),
                "word_0": Bin.values(0),
                "word_mid": Bin.range(1, 6),
                "word_6": Bin.values(6),
                "word_7": Bin.values(7),
            },
            description=(
                "C-ATOMIC-PATH; S-ATOMIC-HIT, S-ATOMIC-MISS-REFILL: 3-bit "
                "atomic word_idx boundary class."
            ),
        ),
        CoverPointDef(
            "atomic_mask_pattern",
            {
                "mask_all_ones": Bin.values("mask_all_ones"),
                "mask_single_byte": Bin.values("mask_single_byte"),
                "mask_first_byte": Bin.values("mask_first_byte"),
                "mask_last_byte": Bin.values("mask_last_byte"),
                "mask_cross_word": Bin.values("mask_cross_word"),
                "mask_multi_byte": Bin.values("mask_multi_byte"),
                "not_applicable": Bin.values("not_applicable"),
            },
            description=(
                "C-ATOMIC-PATH; S-ATOMIC-HIT, S-ATOMIC-MISS-REFILL: 16-bit "
                "atomic byte mask structural class."
            ),
        ),
        CoverPointDef(
            "cmo_opcode_kind",
            {
                "clean": Bin.values("clean"),
                "flush": Bin.values("flush"),
                "inval": Bin.values("inval"),
                "not_applicable": Bin.values("not_applicable"),
            },
            description=(
                "C-CMO-PATH; S-CMO-NORMAL, S-CMO-DENIED-CORRUPT: CMO request "
                "opcode class; exact opcode encoding remains owner-open."
            ),
        ),
        CoverPointDef(
            "backpressure",
            {
                "none": Bin.values("none"),
                "req_valid_ready_hold": Bin.values("req_valid_ready_hold"),
                "resp_valid_ready_hold": Bin.values("resp_valid_ready_hold"),
                "writeback_c_ready_low_hold": Bin.values("writeback_c_ready_low_hold"),
            },
            description=(
                "C-STORE-PATH / C-ATOMIC-PATH / C-CMO-PATH; S-CMO-NORMAL, "
                "S-STORE-MISS-REPLAY, S-ATOMIC-MISS-REFILL: request/response or "
                "writeback valid/ready backpressure phase observed before settling."
            ),
        ),
        CoverPointDef(
            "checked_field",
            {
                "none": Bin.values("none"),
                "store_id": Bin.values("store_id"),
                "store_bytes": Bin.values("store_bytes"),
                "store_hit_resp": Bin.values("store_hit_resp"),
                "store_replay_resp": Bin.values("store_replay_resp"),
                "atomic_data": Bin.values("atomic_data"),
                "atomic_id": Bin.values("atomic_id"),
                "atomic_error_bits": Bin.values("atomic_error_bits"),
                "block_lr_observed": Bin.values("block_lr_observed"),
                "cmo_opcode_address": Bin.values("cmo_opcode_address"),
                "cmo_denied_corrupt": Bin.values("cmo_denied_corrupt"),
                "cmo_response_once": Bin.values("cmo_response_once"),
            },
            description=(
                "C-STORE-PATH / C-ATOMIC-PATH / C-CMO-PATH; all store, atomic "
                "and CMO scenarios: independent comparison field checked before "
                "the coverage sample is emitted."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "operation_backpressure",
            ("operation_kind", "backpressure"),
            include=(
                ("store_hit", "none"),
                ("store_miss_replay", "writeback_c_ready_low_hold"),
                ("store_merge_partial", "none"),
                ("atomic_hit", "none"),
                ("atomic_miss_refill", "writeback_c_ready_low_hold"),
                ("cmo_normal", "none"),
                ("cmo_normal", "req_valid_ready_hold"),
                ("cmo_normal", "resp_valid_ready_hold"),
                ("cmo_denied", "resp_valid_ready_hold"),
                ("cmo_corrupt", "resp_valid_ready_hold"),
            ),
            description=(
                "Required store/atomic/CMO operation/backpressure crosses: "
                "C-STORE-PATH, C-ATOMIC-PATH, C-CMO-PATH; S-STORE-HIT, "
                "S-STORE-MISS-REPLAY, S-STORE-MERGE-PARTIAL, S-ATOMIC-HIT, "
                "S-ATOMIC-MISS-REFILL, S-CMO-NORMAL, S-CMO-DENIED-CORRUPT. "
                "Requires each operation result domain to be sampled with its "
                "specified writeback or CMO request/response backpressure."
            ),
        ),
    ),
    description=(
        "Behavior group G-STORE-ATOMIC-CMO. Requirements R-STORE-PATH, "
        "R-ATOMIC-PATH, R-CMO-PATH. Checkpoints C-STORE-PATH, C-ATOMIC-PATH, "
        "C-CMO-PATH. Scenarios S-STORE-HIT, S-STORE-MISS-REPLAY, "
        "S-STORE-MERGE-PARTIAL, S-ATOMIC-HIT, S-ATOMIC-MISS-REFILL, "
        "S-CMO-NORMAL, S-CMO-DENIED-CORRUPT. Sampling path: store/atomic/CMO "
        "monitor compares independent model bytes, AMO result and protocol "
        "response, then calls sample_store_atomic_cmo()."
    ),
)


def sample_store_atomic_cmo(
    group: CoverGroup,
    *,
    operation_kind: str,
    store_mask: int | None = None,
    atomic_word_idx: int = -1,
    atomic_mask: int | None = None,
    cmo_opcode_kind: str = "not_applicable",
    backpressure: str = "none",
    checked_fields: Sequence[str] = (),
) -> Any:
    """Sample G-STORE-ATOMIC-CMO after independent byte/AMO/protocol comparison."""
    store_mask_pattern = (
        "not_applicable" if store_mask is None else classify_store_mask(store_mask)
    )
    atomic_mask_pattern = (
        "not_applicable" if atomic_mask is None else classify_atomic_mask(atomic_mask)
    )
    fields = tuple(dict.fromkeys(checked_fields)) or ("none",)
    for checked_field in fields:
        record = {
            "operation_kind": operation_kind,
            "store_mask_pattern": store_mask_pattern,
            "atomic_word_idx": -1 if atomic_word_idx is None else int(atomic_word_idx),
            "atomic_mask_pattern": atomic_mask_pattern,
            "cmo_opcode_kind": cmo_opcode_kind,
            "backpressure": backpressure,
            "checked_field": checked_field,
        }
        _sample_complete(group, record, tuple(record))
    return None


PROBE_EVICT = CoverGroupDef(
    "G-PROBE-EVICT",
    (
        CoverPointDef(
            "transaction_kind",
            {
                "probe_hit": Bin.values("probe_hit"),
                "probe_miss": Bin.values("probe_miss"),
                "victim_dirty_evict": Bin.values("victim_dirty_evict"),
                "victim_clean_evict": Bin.values("victim_clean_evict"),
                "victim_release_blocked": Bin.values("victim_release_blocked"),
            },
            description=(
                "C-PROBE-ACK / C-VICTIM-EVICT; S-PROBE-HIT, S-PROBE-MISS, "
                "S-VICTIM-DIRTY-EVICT, S-VICTIM-CLEAN-EVICT, "
                "S-VICTIM-RELEASE-BLOCKED: probe/evict transaction class "
                "observed on B/C/E handshakes."
            ),
        ),
        CoverPointDef(
            "channel",
            {"channel_0": Bin.values(0), "channel_1": Bin.values(1)},
            description=(
                "C-PROBE-ACK / C-VICTIM-EVICT; all probe/evict scenarios: "
                "L2 channel 0 or 1 carrying the probe ack or victim release."
            ),
        ),
        CoverPointDef(
            "checked_aspect",
            {
                "none": Bin.values("none"),
                "probeack_fields": Bin.values("probeack_fields"),
                "probeack_once": Bin.values("probeack_once"),
                "probe_no_early_consume": Bin.values("probe_no_early_consume"),
                "release_fields": Bin.values("release_fields"),
                "release_no_early_consume": Bin.values("release_no_early_consume"),
                "release_block_reject": Bin.values("release_block_reject"),
                "release_ack_recovery": Bin.values("release_ack_recovery"),
            },
            description=(
                "C-PROBE-ACK / C-VICTIM-EVICT; all probe/evict scenarios: "
                "independent TileLink/row-model comparison aspect checked before "
                "sampling the transaction."
            ),
        ),
        CoverPointDef(
            "backpressure",
            {
                "none": Bin.values("none"),
                "b_ready_low_hold": Bin.values("b_ready_low_hold"),
                "c_ready_low_hold": Bin.values("c_ready_low_hold"),
                "e_ready_low_hold": Bin.values("e_ready_low_hold"),
            },
            description=(
                "C-PROBE-ACK / C-VICTIM-EVICT; S-VICTIM-RELEASE-BLOCKED: "
                "valid held with receiver ready low before later acceptance."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "probe_victim_channel",
            ("transaction_kind", "channel"),
            include=(
                ("probe_hit", "channel_0"),
                ("probe_hit", "channel_1"),
                ("probe_miss", "channel_0"),
                ("probe_miss", "channel_1"),
                ("victim_dirty_evict", "channel_0"),
                ("victim_dirty_evict", "channel_1"),
                ("victim_clean_evict", "channel_0"),
                ("victim_clean_evict", "channel_1"),
                ("victim_release_blocked", "channel_0"),
                ("victim_release_blocked", "channel_1"),
            ),
            description=(
                "Required probe/victim channel crosses: C-PROBE-ACK, "
                "C-VICTIM-EVICT; S-PROBE-HIT, S-PROBE-MISS, "
                "S-VICTIM-DIRTY-EVICT, S-VICTIM-CLEAN-EVICT, "
                "S-VICTIM-RELEASE-BLOCKED. Requires each probe/evict class on "
                "both L2 channels without assuming only one channel is used."
            ),
        ),
    ),
    description=(
        "Behavior group G-PROBE-EVICT. Requirements R-PROBE-ACK, "
        "R-VICTIM-EVICT. Checkpoints C-PROBE-ACK, C-VICTIM-EVICT. Scenarios "
        "S-PROBE-HIT, S-PROBE-MISS, S-VICTIM-DIRTY-EVICT, "
        "S-VICTIM-CLEAN-EVICT, S-VICTIM-RELEASE-BLOCKED. Sampling path: "
        "probe/evict monitor compares independent TileLink/row-model fields "
        "and handshake order, then calls sample_probe_evict()."
    ),
)


def sample_probe_evict(
    group: CoverGroup,
    *,
    transaction_kind: str,
    channel: int,
    backpressure: str = "none",
    checked_aspects: Sequence[str] = (),
) -> Any:
    """Sample G-PROBE-EVICT after independent probe/release comparison succeeds."""
    aspects = tuple(dict.fromkeys(checked_aspects)) or ("none",)
    for checked_aspect in aspects:
        record = {
            "transaction_kind": transaction_kind,
            "channel": int(channel),
            "checked_aspect": checked_aspect,
            "backpressure": backpressure,
        }
        _sample_complete(group, record, tuple(record))
    return None


ERROR_PROP = CoverGroupDef(
    "G-ERROR",
    (
        CoverPointDef(
            "error_kind",
            {
                "denied": Bin.values("denied"),
                "corrupt": Bin.values("corrupt"),
            },
            description=(
                "C-ERROR-PROP; S-ERROR-DENIED, S-ERROR-CORRUPT: injected refill "
                "error result domain (denied or corrupt)."
            ),
        ),
        CoverPointDef(
            "observer",
            {
                "none": Bin.values("none"),
                "io_error_valid": Bin.values("io_error_valid"),
                "io_error_paddr_match": Bin.values("io_error_paddr_match"),
                "load_tl_denied": Bin.values("load_tl_denied"),
                "load_tl_corrupt": Bin.values("load_tl_corrupt"),
                "atomic_tl_denied": Bin.values("atomic_tl_denied"),
                "atomic_tl_corrupt": Bin.values("atomic_tl_corrupt"),
                "cmo_denied": Bin.values("cmo_denied"),
                "cmo_corrupt": Bin.values("cmo_corrupt"),
            },
            description=(
                "C-ERROR-PROP; S-ERROR-DENIED, S-ERROR-CORRUPT: each public "
                "error observer compared against the independent injected-error "
                "expectation before sampling."
            ),
        ),
        CoverPointDef(
            "mapping_status",
            {
                "owner_mapping_open": Bin.values("owner_mapping_open"),
                "owner_mapping_confirmed": Bin.values("owner_mapping_confirmed"),
            },
            description=(
                "C-ERROR-PROP; S-ERROR-DENIED, S-ERROR-CORRUPT: severity and "
                "errorSource mapping status; open until an independent owner "
                "contract is supplied, so no invented expected values are sampled."
            ),
        ),
    ),
    description=(
        "Behavior group G-ERROR. Requirement R-ERROR-PROP. Checkpoint "
        "C-ERROR-PROP. Scenarios S-ERROR-DENIED, S-ERROR-CORRUPT. Sampling "
        "path: error monitor checks public io_error/response error bits "
        "against the independent injected-error expectation, then calls "
        "sample_error_prop(); severity/errorSource mapping remains open."
    ),
)


def sample_error_prop(
    group: CoverGroup,
    *,
    error_kind: str,
    observers: Sequence[str] = (),
    mapping_status: str = "owner_mapping_open",
) -> Any:
    """Sample G-ERROR after public error observer comparison succeeds."""
    items = tuple(dict.fromkeys(observers)) or ("none",)
    for observer in items:
        record = {
            "error_kind": error_kind,
            "observer": observer,
            "mapping_status": mapping_status,
        }
        _sample_complete(group, record, tuple(record))
    return None


DUAL_CHANNEL = CoverGroupDef(
    "G-DUAL-CHANNEL",
    (
        CoverPointDef(
            "active_channel",
            {"channel_0": Bin.values(0), "channel_1": Bin.values(1)},
            description=(
                "C-DUAL-CHANNEL; S-DUAL-CH0, S-DUAL-CH1: L2 channel 0 or 1 "
                "observed carrying the accepted refill transaction."
            ),
        ),
        CoverPointDef(
            "peer_idle",
            {
                "peer_idle_confirmed": Bin.values("peer_idle_confirmed"),
            },
            description=(
                "C-DUAL-CHANNEL; S-DUAL-CH0, S-DUAL-CH1: the non-selected "
                "channel observed idle while the selected channel is active."
            ),
        ),
        CoverPointDef(
            "identity_field",
            {
                "none": Bin.values("none"),
                "source_preserved": Bin.values("source_preserved"),
                "sink_preserved": Bin.values("sink_preserved"),
                "address_preserved": Bin.values("address_preserved"),
                "user_fields_preserved": Bin.values("user_fields_preserved"),
            },
            description=(
                "C-DUAL-CHANNEL; S-DUAL-CH0, S-DUAL-CH1: request/downstream "
                "identity and payload fields compared for preservation."
            ),
        ),
        CoverPointDef(
            "transaction_stage",
            {
                "a_acquire": Bin.values("a_acquire"),
                "d_refill": Bin.values("d_refill"),
                "c_release": Bin.values("c_release"),
                "b_probe": Bin.values("b_probe"),
                "e_grant": Bin.values("e_grant"),
            },
            description=(
                "C-DUAL-CHANNEL; S-DUAL-CH0, S-DUAL-CH1: L2 channel handshake "
                "stage observed on the selected channel."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "channel_stage",
            ("active_channel", "transaction_stage"),
            include=(
                ("channel_0", "a_acquire"),
                ("channel_0", "d_refill"),
                ("channel_0", "c_release"),
                ("channel_0", "b_probe"),
                ("channel_0", "e_grant"),
                ("channel_1", "a_acquire"),
                ("channel_1", "d_refill"),
                ("channel_1", "c_release"),
                ("channel_1", "b_probe"),
                ("channel_1", "e_grant"),
            ),
            description=(
                "Required dual-channel stage crosses: C-DUAL-CHANNEL; "
                "S-DUAL-CH0, S-DUAL-CH1. Requires each L2 channel to be "
                "checked on A acquire, D refill, C release, B probe and E grant."
            ),
        ),
    ),
    description=(
        "Behavior group G-DUAL-CHANNEL. Requirement R-DUAL-CHANNEL. Checkpoint "
        "C-DUAL-CHANNEL. Scenarios S-DUAL-CH0, S-DUAL-CH1, "
        "S-OOD-THIRD-CHANNEL. Sampling path: dual-channel monitor checks the "
        "selected channel, peer idle state and identity fields against the "
        "independent mapping/history, then calls sample_dual_channel(). "
        "S-OOD-THIRD-CHANNEL is out of domain (MemBlock boundary) and has no bin."
    ),
)


def sample_dual_channel(
    group: CoverGroup,
    *,
    active_channel: int,
    peer_idle: str = "peer_idle_confirmed",
    transaction_stage: str = "a_acquire",
    identity_fields: Sequence[str] = (),
) -> Any:
    """Sample G-DUAL-CHANNEL after channel/identity comparison succeeds."""
    items = tuple(dict.fromkeys(identity_fields)) or ("none",)
    for identity_field in items:
        record = {
            "active_channel": int(active_channel),
            "peer_idle": peer_idle,
            "identity_field": identity_field,
            "transaction_stage": transaction_stage,
        }
        _sample_complete(group, record, tuple(record))
    return None


PREFETCH_WFI = CoverGroupDef(
    "G-PREFETCH",
    (
        CoverPointDef(
            "interface_event",
            {
                "prefetch_req_accepted": Bin.values("prefetch_req_accepted"),
                "prefetch_req_backpressure_hold": Bin.values("prefetch_req_backpressure_hold"),
                "hint_0_level": Bin.values("hint_0_level"),
                "hint_1_level": Bin.values("hint_1_level"),
                "pf_store_only_level": Bin.values("pf_store_only_level"),
                "pf_ctrl_0_observed": Bin.values("pf_ctrl_0_observed"),
                "pf_ctrl_1_observed": Bin.values("pf_ctrl_1_observed"),
                "sms_agt_evict_valid": Bin.values("sms_agt_evict_valid"),
                "wfi_req_low": Bin.values("wfi_req_low"),
                "wfi_req_high": Bin.values("wfi_req_high"),
                "wfi_safe_low": Bin.values("wfi_safe_low"),
                "wfi_safe_high": Bin.values("wfi_safe_high"),
            },
            description=(
                "C-PREFETCH-HINT / C-WFI-PATH; S-PREFETCH-REQ, "
                "S-PREFETCH-HINT-LEVEL, S-WFI-PATH: direct-interface event "
                "class observed on the public prefetch/hint/pf_ctrl/agent/wfi ports."
            ),
        ),
        CoverPointDef(
            "field_checked",
            {
                "none": Bin.values("none"),
                "prefetch_paddr_vaddr_pf_source": Bin.values("prefetch_paddr_vaddr_pf_source"),
                "hint_source_id": Bin.values("hint_source_id"),
                "pf_ctrl_enable_confidence": Bin.values("pf_ctrl_enable_confidence"),
                "sms_agt_evict_vaddr": Bin.values("sms_agt_evict_vaddr"),
                "no_fabricated_ready": Bin.values("no_fabricated_ready"),
            },
            description=(
                "C-PREFETCH-HINT / C-WFI-PATH; S-PREFETCH-REQ, "
                "S-PREFETCH-HINT-LEVEL, S-WFI-PATH: payload/direction "
                "comparison aspect verified before sampling."
            ),
        ),
        CoverPointDef(
            "hint_valid_combo",
            {
                "none": Bin.values(0),
                "hint0_only": Bin.values(1),
                "hint1_only": Bin.values(2),
                "both": Bin.values(3),
                "not_applicable": Bin.values(-1),
            },
            description=(
                "C-PREFETCH-HINT; S-PREFETCH-HINT-LEVEL: two-bit combination "
                "of io_l2_hint_0_valid and io_l2_hint_1_valid levels."
            ),
        ),
        CoverPointDef(
            "pf_store_only_level",
            {
                "not_applicable": Bin.values(-1),
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description=(
                "C-PREFETCH-HINT; S-PREFETCH-HINT-LEVEL: io_l2_pf_store_only "
                "held level observed without a ready handshake."
            ),
        ),
        CoverPointDef(
            "wfi_req_level",
            {
                "not_applicable": Bin.values(-1),
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description=(
                "C-WFI-PATH; S-WFI-PATH: io_wfi_wfiReq held input level."
            ),
        ),
        CoverPointDef(
            "wfi_safe_level",
            {
                "not_applicable": Bin.values(-1),
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description=(
                "C-WFI-PATH; S-WFI-PATH: io_wfi_wfiSafe observed level; safety "
                "window semantics remain owner-open."
            ),
        ),
    ),
    description=(
        "Behavior group G-PREFETCH. Requirements R-PREFETCH-HINT, R-WFI-PATH. "
        "Checkpoints C-PREFETCH-HINT, C-WFI-PATH. Scenarios S-PREFETCH-REQ, "
        "S-PREFETCH-HINT-LEVEL, S-WFI-PATH. Sampling path: interface monitor "
        "compares same-cycle direct pass-through and handshake handling, then "
        "calls sample_prefetch_wfi(); filtering/priority/wfiSafe semantics stay open."
    ),
)


def sample_prefetch_wfi(
    group: CoverGroup,
    *,
    interface_event: str,
    field_checked: str = "none",
    hint_valid_combo: int = -1,
    pf_store_only_level: int = -1,
    wfi_req_level: int = -1,
    wfi_safe_level: int = -1,
) -> Any:
    """Sample G-PREFETCH after direct pass-through/level comparison succeeds."""
    record = {
        "interface_event": interface_event,
        "field_checked": field_checked,
        "hint_valid_combo": int(hint_valid_combo),
        "pf_store_only_level": int(pf_store_only_level),
        "wfi_req_level": int(wfi_req_level),
        "wfi_safe_level": int(wfi_safe_level),
    }
    return _sample_complete(group, record, tuple(record))


LSU_SIDEBAND = CoverGroupDef(
    "G-LSU-SIDEBAND",
    (
        CoverPointDef(
            "sideband_group",
            {
                name: Bin.values(name)
                for name in (
                    "forward_D_0_0",
                    "forward_D_0_1",
                    "forward_D_1_0",
                    "forward_D_1_1",
                    "forward_D_2_0",
                    "forward_D_2_1",
                    "mshr_0",
                    "mshr_1",
                    "mshr_2",
                    "mshrStData_0",
                    "mshrStData_1",
                    "mshrStData_2",
                    "loadWakeup_0",
                    "loadWakeup_1",
                    "release",
                    "l1Miss",
                    "mshr_store_empty",
                )
            },
            description=(
                "C-LSU-FORWARD / C-LSU-EVENT; S-LSU-FORWARD, S-LSU-EVENT: "
                "each public forward/mshr/mshrStData/wakeup/release/l1Miss/"
                "mshr_store_empty port group observed and paired."
            ),
        ),
        CoverPointDef(
            "mshr_id",
            {
                "not_applicable": Bin.values(-1),
                "mshr_0": Bin.values(0),
                "mshr_1": Bin.values(1),
                "mshr_2": Bin.values(2),
                "mshr_other_legal": Bin.range(3, 15),
            },
            description=(
                "C-LSU-FORWARD / C-LSU-EVENT; S-LSU-FORWARD, S-LSU-EVENT: "
                "4-bit mshrId identity class observed on request/response or event."
            ),
        ),
        CoverPointDef(
            "field_checked",
            {
                "none": Bin.values("none"),
                "forward_s0req_valid_id": Bin.values("forward_s0req_valid_id"),
                "forward_s1req_paddr": Bin.values("forward_s1req_paddr"),
                "forward_s2resp_fields": Bin.values("forward_s2resp_fields"),
                "mshr_fields": Bin.values("mshr_fields"),
                "mshr_st_data_fields": Bin.values("mshr_st_data_fields"),
                "wakeup_valid_id": Bin.values("wakeup_valid_id"),
                "release_valid_paddr": Bin.values("release_valid_paddr"),
                "l1miss_level": Bin.values("l1miss_level"),
                "mshr_store_empty_level": Bin.values("mshr_store_empty_level"),
            },
            description=(
                "C-LSU-FORWARD / C-LSU-EVENT; S-LSU-FORWARD, S-LSU-EVENT: "
                "identity or field comparison performed before sampling."
            ),
        ),
        CoverPointDef(
            "event_kind",
            {
                "none": Bin.values("none"),
                "wakeup_0_valid": Bin.values("wakeup_0_valid"),
                "wakeup_1_valid": Bin.values("wakeup_1_valid"),
                "release_valid": Bin.values("release_valid"),
                "l1miss_high": Bin.values("l1miss_high"),
                "mshr_store_empty_high": Bin.values("mshr_store_empty_high"),
            },
            description=(
                "C-LSU-EVENT; S-LSU-EVENT: wakeup/release/l1Miss/"
                "mshr_store_empty event or level class observed without "
                "inventing a ready handshake."
            ),
        ),
        CoverPointDef(
            "timing_relation",
            {
                "same_cycle_passthrough": Bin.values("same_cycle_passthrough"),
                "not_applicable": Bin.values("not_applicable"),
            },
            description=(
                "C-LSU-FORWARD / C-LSU-EVENT; S-LSU-FORWARD, S-LSU-EVENT: "
                "same-cycle direct pass-through confirmed; timing semantics of "
                "wakeup/release/l1Miss remain owner-open."
            ),
        ),
    ),
    description=(
        "Behavior group G-LSU-SIDEBAND. Requirements R-LSU-FORWARD, "
        "R-LSU-EVENT. Checkpoints C-LSU-FORWARD, C-LSU-EVENT. Scenarios "
        "S-LSU-FORWARD, S-LSU-EVENT. Sampling path: sideband monitor compares "
        "same-cycle field/identity values on miss/mshr windows, then calls "
        "sample_lsu_sideband(); field semantics and event timing remain open."
    ),
)


def sample_lsu_sideband(
    group: CoverGroup,
    *,
    sideband_group: str,
    mshr_id: int = -1,
    event_kind: str = "none",
    timing_relation: str = "same_cycle_passthrough",
    checked_fields: Sequence[str] = (),
) -> Any:
    """Sample G-LSU-SIDEBAND after same-cycle identity/field comparison succeeds."""
    fields = tuple(dict.fromkeys(checked_fields)) or ("none",)
    for checked_field in fields:
        record = {
            "sideband_group": sideband_group,
            "mshr_id": int(mshr_id),
            "field_checked": checked_field,
            "event_kind": event_kind,
            "timing_relation": timing_relation,
        }
        _sample_complete(group, record, tuple(record))
    return None


PERF = CoverGroupDef(
    "G-PERF",
    (
        CoverPointDef(
            "channel_index",
            {f"channel_{index}": Bin.values(index) for index in range(42)},
            description=(
                "C-PERF-LATENCY; S-PERF-STRUCT, S-PERF-DYNAMIC: each of the "
                "42 io_perf_N_value output channels observed/paired."
            ),
        ),
        CoverPointDef(
            "window_stage",
            {
                "static_structure": Bin.values("static_structure"),
                "reset_asserted": Bin.values("reset_asserted"),
                "reset_released": Bin.values("reset_released"),
                "event_window": Bin.values("event_window"),
            },
            description=(
                "C-PERF-LATENCY; S-PERF-STRUCT, S-PERF-DYNAMIC: static "
                "two-stage structure check or dynamic reset/event observation "
                "window; public event-to-output latency remains owner-open."
            ),
        ),
        CoverPointDef(
            "value_class",
            {
                "six_bit_zero": Bin.values(0),
                "six_bit_nonzero": Bin.range(1, 63),
            },
            description=(
                "C-PERF-LATENCY; S-PERF-DYNAMIC: observed 6-bit perf value "
                "class (zero versus nonzero); reset value is not assumed."
            ),
        ),
        CoverPointDef(
            "check_aspect",
            {
                "none": Bin.values("none"),
                "width_6bit": Bin.values("width_6bit"),
                "two_stage_regs": Bin.values("two_stage_regs"),
                "no_reset_branch": Bin.values("no_reset_branch"),
                "dcache_source_wire": Bin.values("dcache_source_wire"),
                "output_deterministic": Bin.values("output_deterministic"),
            },
            description=(
                "C-PERF-LATENCY; S-PERF-STRUCT, S-PERF-DYNAMIC: static or "
                "dynamic aspect checked against the independent structure "
                "parser or deterministic output observation."
            ),
        ),
    ),
    description=(
        "Behavior group G-PERF. Requirement R-PERF-LATENCY. Checkpoint "
        "C-PERF-LATENCY. Scenarios S-PERF-STRUCT, S-PERF-DYNAMIC. Sampling "
        "path: static structure parser or dynamic perf monitor compares the "
        "observed value/position, then calls sample_perf(); total latency and "
        "reset value remain open without an independent contract."
    ),
)


def sample_perf(
    group: CoverGroup,
    *,
    channel_index: int,
    window_stage: str,
    value: int = 0,
    checked_aspects: Sequence[str] = (),
) -> Any:
    """Sample G-PERF after the corresponding structure/value check succeeds."""
    value = int(value) & 0x3F
    aspects = tuple(dict.fromkeys(checked_aspects)) or ("none",)
    for check_aspect in aspects:
        record = {
            "channel_index": int(channel_index),
            "window_stage": window_stage,
            "value_class": value,
            "check_aspect": check_aspect,
        }
        _sample_complete(group, record, tuple(record))
    return None


RESET_IDLE_PIN_FIELDS = {
    "reset": "reset",
    "l2_0_a_valid": "auto_client_nodes_out_0_a_valid",
    "l2_1_a_valid": "auto_client_nodes_out_1_a_valid",
    "l2_0_c_valid": "auto_client_nodes_out_0_c_valid",
    "l2_1_c_valid": "auto_client_nodes_out_1_c_valid",
    "l2_0_b_ready": "auto_client_nodes_out_0_b_ready",
    "l2_1_b_ready": "auto_client_nodes_out_1_b_ready",
    "l2_0_d_ready": "auto_client_nodes_out_0_d_ready",
    "l2_1_d_ready": "auto_client_nodes_out_1_d_ready",
    "lsu_load_0_resp_miss": "io_lsu_load_0_resp_bits_miss",
    "lsu_load_1_resp_miss": "io_lsu_load_1_resp_bits_miss",
    "lsu_load_2_resp_miss": "io_lsu_load_2_resp_bits_miss",
    "l1_miss": "io_l1Miss",
    "mshr_store_empty": "io_mshr_store_empty",
}

RESET_IDLE = CoverGroupDef(
    "G-RESET-IDLE",
    tuple(
        CoverPointDef(field_name, _levels(), description=description)
        for field_name, description in (
            (
                "reset",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE, S-RESET-SCRUB-FIRST-LOAD: "
                "reset input level observed on RisingEdge(clock); asserted and "
                "inactive windows are recorded without assuming cleanup length.",
            ),
            (
                "l2_0_a_valid",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 0 A valid level "
                "observed while idle/reset; no fabricated transaction expected.",
            ),
            (
                "l2_1_a_valid",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 1 A valid level "
                "observed while idle/reset; no fabricated transaction expected.",
            ),
            (
                "l2_0_c_valid",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 0 C valid level "
                "observed while idle/reset.",
            ),
            (
                "l2_1_c_valid",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 1 C valid level "
                "observed while idle/reset.",
            ),
            (
                "l2_0_b_ready",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 0 B ready level "
                "observed while idle/reset.",
            ),
            (
                "l2_1_b_ready",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 1 B ready level "
                "observed while idle/reset.",
            ),
            (
                "l2_0_d_ready",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 0 D ready level "
                "observed while idle/reset.",
            ),
            (
                "l2_1_d_ready",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: L2 channel 1 D ready level "
                "observed while idle/reset.",
            ),
            (
                "lsu_load_0_resp_miss",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE, S-RESET-SCRUB-FIRST-LOAD: "
                "LSU load lane 0 response miss level observed while idle/reset "
                "(the exported wrapper has no load resp_valid pin).",
            ),
            (
                "lsu_load_1_resp_miss",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE, S-RESET-SCRUB-FIRST-LOAD: "
                "LSU load lane 1 response miss level observed while idle/reset "
                "(the exported wrapper has no load resp_valid pin).",
            ),
            (
                "lsu_load_2_resp_miss",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE, S-RESET-SCRUB-FIRST-LOAD: "
                "LSU load lane 2 response miss level observed while idle/reset "
                "(the exported wrapper has no load resp_valid pin).",
            ),
            (
                "l1_miss",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: io_l1Miss level observed "
                "during reset/idle windows.",
            ),
            (
                "mshr_store_empty",
                "C-RESET-SCRUB-IDLE; S-RESET-IDLE: io_mshr_store_empty level "
                "observed during reset/idle windows.",
            ),
        )
    ),
    description=(
        "Behavior group G-RESET-IDLE. Requirement R-RESET-SCRUB-IDLE. Checkpoint "
        "C-RESET-SCRUB-IDLE. Scenarios S-RESET-IDLE, "
        "S-RESET-SCRUB-FIRST-LOAD. Sampling path: reset_idle_execution() binds "
        "the public reset/A/C/B/D/LSU-resp/l1Miss/mshr_store_empty level pins "
        "with RisingEdge(clock) and returns Execution(backend, coverage=[group]); "
        "cleanup cycle count and reset release semantics remain owner-open."
    ),
)


def reset_idle_execution(
    backend: Any,
    clock: Any,
    pins: Mapping[str, Any],
    *,
    instance: str = "dcachewrapper.reset_idle",
    strategy: str = "auto",
) -> Execution:
    """Bind G-RESET-IDLE direct level pins on RisingEdge(clock)."""
    missing = [pin for pin in RESET_IDLE_PIN_FIELDS.values() if pin not in pins]
    if missing:
        raise KeyError(f"reset_idle_execution missing public pins: {missing}")
    fields = {
        field_name: pins[pin_name]
        for field_name, pin_name in RESET_IDLE_PIN_FIELDS.items()
    }
    group = RESET_IDLE.instantiate(instance)
    group.bind(
        trigger=RisingEdge(clock),
        fields=fields,
        strategy=strategy,
        contract="C-RESET-SCRUB-IDLE",
    )
    return Execution(backend, coverage=[group])


IFACE = CoverGroupDef(
    "G-IFACE",
    (
        CoverPointDef(
            "structure_checked",
            {
                name: Bin.values(name)
                for name in (
                    "single_clock_input",
                    "single_reset_input",
                    "perf_posedge_no_reset",
                    "aux_clock_sideband",
                    "bore_children_22",
                    "sig_from_srams_280",
                    "bore_inputs_18",
                    "bore_outputs_4",
                    "direct_identity_connections",
                )
            },
            description=(
                "C-CLOCK-RESET / C-BORE-SRAM; S-CLOCK-RESET, "
                "S-BORE-SRAM-STRUCT: each static clock/reset/always-block and "
                "302-port bore/SRAM structure fact checked by the independent "
                "parser before sampling."
            ),
        ),
        CoverPointDef(
            "port_group",
            {
                "clock_reset": Bin.values("clock_reset"),
                "bore_children_bd": Bin.values("bore_children_bd"),
                "sig_from_srams": Bin.values("sig_from_srams"),
            },
            description=(
                "C-CLOCK-RESET / C-BORE-SRAM; S-CLOCK-RESET, "
                "S-BORE-SRAM-STRUCT: wrapper boundary port group whose "
                "direction, width and direct connection were paired."
            ),
        ),
        CoverPointDef(
            "direction",
            {
                "input": Bin.values("input"),
                "output": Bin.values("output"),
            },
            description=(
                "C-CLOCK-RESET / C-BORE-SRAM; S-CLOCK-RESET, "
                "S-BORE-SRAM-STRUCT: paired port direction class."
            ),
        ),
        CoverPointDef(
            "bore_dynamic_status",
            {
                "open_no_contract": Bin.values("open_no_contract"),
            },
            description=(
                "C-BORE-SRAM; S-BORE-SRAM-DYNAMIC: SRAM/bore dynamic behavior "
                "is recorded as open without an independent macro contract; "
                "port direct connection is not counted as dynamic proof."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "iface_port_direction",
            ("port_group", "direction"),
            include=(
                ("clock_reset", "input"),
                ("bore_children_bd", "input"),
                ("bore_children_bd", "output"),
                ("sig_from_srams", "input"),
            ),
            description=(
                "Required interface port group/direction crosses: "
                "C-CLOCK-RESET, C-BORE-SRAM; S-CLOCK-RESET, "
                "S-BORE-SRAM-STRUCT. Covers every legal wrapper boundary "
                "direction for clock/reset and bore/SRAM port groups."
            ),
        ),
    ),
    description=(
        "Behavior group G-IFACE. Requirements R-CLOCK-RESET, R-BORE-SRAM. "
        "Checkpoints C-CLOCK-RESET, C-BORE-SRAM. Scenarios S-CLOCK-RESET, "
        "S-BORE-SRAM-STRUCT, S-BORE-SRAM-DYNAMIC. Sampling path: static "
        "port/always-block parser calls sample_iface(); dynamic SRAM behavior "
        "stays open/deferred."
    ),
)


def sample_iface(
    group: CoverGroup,
    *,
    structure_checked: str,
    port_group: str,
    direction: str,
    bore_dynamic_status: str = "open_no_contract",
) -> Any:
    """Sample G-IFACE after the corresponding static structure pairing passes."""
    record = {
        "structure_checked": structure_checked,
        "port_group": port_group,
        "direction": direction,
        "bore_dynamic_status": bore_dynamic_status,
    }
    return _sample_complete(group, record, tuple(record))


SELFTEST_AUX = CoverGroupDef(
    "AUX-SELFTEST",
    (
        CoverPointDef(
            "model_section",
            {
                "groups": Bin.values("groups"),
                "points": Bin.values("points"),
                "bins": Bin.values("bins"),
                "checkpoints": Bin.values("checkpoints"),
                "scenarios": Bin.values("scenarios"),
                "sampling_paths": Bin.values("sampling_paths"),
            },
            description=(
                "Auxiliary capture=False self-check only; covers consistency of "
                "the coverage model sections across all formal behavior groups. "
                "Not DUT functional coverage credit."
            ),
        ),
        CoverPointDef(
            "schema_ok",
            {"ok": Bin.values("ok")},
            description=(
                "Auxiliary capture=False self-check marker sampled only after "
                "the local report assertions succeed."
            ),
        ),
    ),
    description=(
        "Auxiliary self-check coverage group (capture=False). It supports "
        "local sampling and report() assertions for coverage model consistency "
        "and is isolated from formal functional coverage JSON."
    ),
)


def selftest_aux_group(instance: str = "dcachewrapper.selftest.aux") -> CoverGroup:
    """Return the auxiliary capture=False group for local self-checks."""
    return SELFTEST_AUX.instantiate(instance, capture=False)


GROUP_DEFS = {
    "G-PORTMAP": PORTMAP,
    "G-BASELINE-CONFLICT": BASELINE_CONFLICT,
    "G-ADDR-DOMAIN": ADDR_DOMAIN,
    "G-RENAME-SPEC": RENAME_SPEC,
    "G-LOAD": LOAD,
    "G-STORE-ATOMIC-CMO": STORE_ATOMIC_CMO,
    "G-PROBE-EVICT": PROBE_EVICT,
    "G-ERROR": ERROR_PROP,
    "G-DUAL-CHANNEL": DUAL_CHANNEL,
    "G-PREFETCH": PREFETCH_WFI,
    "G-LSU-SIDEBAND": LSU_SIDEBAND,
    "G-PERF": PERF,
    "G-RESET-IDLE": RESET_IDLE,
    "G-IFACE": IFACE,
}

GROUP_INSTANCE_NAMES = {
    "G-PORTMAP": "dcachewrapper.portmap",
    "G-BASELINE-CONFLICT": "dcachewrapper.baseline_conflict",
    "G-ADDR-DOMAIN": "dcachewrapper.addr_domain",
    "G-RENAME-SPEC": "dcachewrapper.rename_spec",
    "G-LOAD": "dcachewrapper.load",
    "G-STORE-ATOMIC-CMO": "dcachewrapper.store_atomic_cmo",
    "G-PROBE-EVICT": "dcachewrapper.probe_evict",
    "G-ERROR": "dcachewrapper.error",
    "G-DUAL-CHANNEL": "dcachewrapper.dual_channel",
    "G-PREFETCH": "dcachewrapper.prefetch",
    "G-LSU-SIDEBAND": "dcachewrapper.lsu_sideband",
    "G-PERF": "dcachewrapper.perf",
    "G-RESET-IDLE": "dcachewrapper.reset_idle",
    "G-IFACE": "dcachewrapper.iface",
}

SAMPLING_PATHS = {
    "G-PORTMAP": sample_portmap,
    "G-BASELINE-CONFLICT": sample_baseline_conflict,
    "G-ADDR-DOMAIN": sample_addr_domain,
    "G-RENAME-SPEC": sample_rename_spec,
    "G-LOAD": sample_load,
    "G-STORE-ATOMIC-CMO": sample_store_atomic_cmo,
    "G-PROBE-EVICT": sample_probe_evict,
    "G-ERROR": sample_error_prop,
    "G-DUAL-CHANNEL": sample_dual_channel,
    "G-PREFETCH": sample_prefetch_wfi,
    "G-LSU-SIDEBAND": sample_lsu_sideband,
    "G-PERF": sample_perf,
    "G-RESET-IDLE": reset_idle_execution,
    "G-IFACE": sample_iface,
}

FORMAL_GROUP_DEFINITIONS = tuple(GROUP_DEFS[bg] for bg in BEHAVIOR_GROUP_IDS)


def instantiate_group(
    behavior_group_id: str,
    *,
    instance: str | None = None,
    capture: bool = True,
) -> CoverGroup:
    """Instantiate one formal group with its stable traceable instance name."""
    if behavior_group_id not in GROUP_DEFS:
        raise KeyError(f"unknown behavior group: {behavior_group_id}")
    name = instance or GROUP_INSTANCE_NAMES[behavior_group_id]
    return GROUP_DEFS[behavior_group_id].instantiate(name, capture=capture)


__all__ = [
    "BEHAVIOR_GROUP_IDS",
    "CHECKPOINT_IDS",
    "SCENARIO_IDS",
    "BEHAVIOR_GROUP_TRACEABILITY",
    "GROUP_DEFS",
    "GROUP_INSTANCE_NAMES",
    "FORMAL_GROUP_DEFINITIONS",
    "SAMPLING_PATHS",
    "SELFTEST_AUX",
    "instantiate_group",
    "selftest_aux_group",
    "classify_load_mask",
    "classify_store_mask",
    "classify_atomic_mask",
    "sample_portmap",
    "sample_baseline_conflict",
    "sample_addr_domain",
    "sample_rename_spec",
    "sample_load",
    "sample_store_atomic_cmo",
    "sample_probe_evict",
    "sample_error_prop",
    "sample_dual_channel",
    "sample_prefetch_wfi",
    "sample_lsu_sideband",
    "sample_perf",
    "sample_iface",
    "reset_idle_execution",
    "RESET_IDLE_PIN_FIELDS",
]
