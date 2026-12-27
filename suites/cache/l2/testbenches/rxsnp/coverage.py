"""Behavior-equivalence coverage model for the RXSNP leaf contract.

The formal groups mirror the five behavior families in
``docs/spec/verification/rxsnp.md``: G-QUEUE, G-BLOCK, G-RELEASE, G-MAP and
G-RESET.  Sampling methods accept snapshots only after the corresponding
checker comparison has succeeded.  The environment owns pin driving and
monitoring; this module never reads DUT internals or manufactures expected
values.

Diagnostic multi-hit samples are isolated in capture=False groups.  They can
never close a formal bin or the O-MSHR/O-PARENT-CONSUME gaps.
"""
from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import CrossDef


SLOT_COUNT = 16
BOUNDARY_SLOTS = (0, 7, 15)
METADATA_FIELDS = (
    "dirty",
    "state",
    "clients",
    "alias",
    "prefetch",
    "prefetch_src",
    "accessed",
    "tag_err",
    "data_err",
    "cdp_pf_depth",
)
SAVED_FIELDS = (
    "src_id",
    "txn_id",
    "fwd_nid",
    "fwd_txn_id",
    "opcode",
    "address",
    "ret_to_src",
    "trace_tag",
)
DERIVED_FIELDS = ("tag", "set", "off", "chi_opcode")
IDENTITY_FIELDS = ("src_id", "txn_id", "fwd_nid", "fwd_txn_id")
OMITTED_ATTRIBUTES = (
    "qos",
    "ns",
    "do_not_go_to_sd",
    "mpam_perf_mon_group",
    "mpam_part_id",
    "mpam_mpam_ns",
)

_INPUT_WIDTHS = {
    "src_id": 11,
    "txn_id": 12,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "opcode": 5,
    "address": 45,
    "qos": 4,
    "ns": 1,
    "do_not_go_to_sd": 1,
    "ret_to_src": 1,
    "trace_tag": 1,
    "mpam_perf_mon_group": 1,
    "mpam_part_id": 9,
    "mpam_mpam_ns": 1,
}

_TASK_WIDTHS = {
    "src_id": 11,
    "txn_id": 12,
    "fwd_nid": 11,
    "fwd_txn_id": 12,
    "chi_opcode": 7,
    "tag": 30,
    "set": 10,
    "off": 6,
    "slot": 4,
    "dirty": 1,
    "state": 2,
    "clients": 1,
    "alias": 2,
    "prefetch": 1,
    "prefetch_src": 4,
    "accessed": 1,
    "tag_err": 1,
    "data_err": 1,
    "cdp_pf_depth": 2,
}

_TASK_ALIASES = {
    "chi_opcode": ("chi_opcode", "opcode", "io_task_bits_chiOpcode"),
    "off": ("off", "offset_bytes", "io_task_bits_off"),
    "src_id": ("src_id", "io_task_bits_srcID"),
    "txn_id": ("txn_id", "io_task_bits_txnID"),
    "fwd_nid": ("fwd_nid", "io_task_bits_fwdNID"),
    "fwd_txn_id": ("fwd_txn_id", "io_task_bits_fwdTxnID"),
    "ret_to_src": ("ret_to_src", "io_task_bits_retToSrc"),
    "trace_tag": ("trace_tag", "io_task_bits_traceTag"),
    "hit": ("hit", "snp_hit_release", "io_task_bits_snpHitRelease"),
    "slot": ("slot", "snp_hit_release_idx", "io_task_bits_snpHitReleaseIdx"),
    "to_inval": ("to_inval", "io_task_bits_snpHitReleaseToInval"),
    "to_clean": ("to_clean", "io_task_bits_snpHitReleaseToClean"),
    "with_data": ("with_data", "io_task_bits_snpHitReleaseWithData"),
    "dirty": ("dirty", "meta_dirty", "io_task_bits_snpHitReleaseMeta_dirty"),
    "state": ("state", "meta_state", "io_task_bits_snpHitReleaseMeta_state"),
    "clients": ("clients", "meta_clients", "io_task_bits_snpHitReleaseMeta_clients"),
    "alias": ("alias", "meta_alias", "io_task_bits_snpHitReleaseMeta_alias"),
    "prefetch": ("prefetch", "meta_prefetch", "io_task_bits_snpHitReleaseMeta_prefetch"),
    "prefetch_src": (
        "prefetch_src",
        "meta_prefetch_src",
        "io_task_bits_snpHitReleaseMeta_prefetchSrc",
    ),
    "accessed": ("accessed", "meta_accessed", "io_task_bits_snpHitReleaseMeta_accessed"),
    "tag_err": ("tag_err", "meta_tag_err", "io_task_bits_snpHitReleaseMeta_tagErr"),
    "data_err": ("data_err", "meta_data_err", "io_task_bits_snpHitReleaseMeta_dataErr"),
    "cdp_pf_depth": (
        "cdp_pf_depth",
        "meta_cdp_pf_depth",
        "io_task_bits_snpHitReleaseMeta_cdpPfDepth",
    ),
}


class SampleDomain(str, Enum):
    """Admission domain for a coverage snapshot."""

    FORMAL = "formal"
    DIAGNOSTIC = "diagnostic"


def _point(name: str, values: Sequence[Any], description: str) -> CoverPointDef:
    bins = {str(value): Bin.values(value) for value in values}
    if len(bins) != len(values):
        raise ValueError(f"duplicate bin values for coverage point {name}")
    return CoverPointDef(name, bins, description=description)


def _field(mapping: Mapping[str, Any] | None, canonical: str) -> int | None:
    if mapping is None:
        return None
    for alias in _TASK_ALIASES.get(canonical, (canonical,)):
        if alias in mapping:
            value = mapping[alias]
            if value is None:
                return None
            return int(value)
    return None


def _metadata(mapping: Mapping[str, Any] | None, field: str) -> int | None:
    if mapping is None:
        return None
    aliases = (
        field,
        f"meta_{field}",
        f"snpHitReleaseMeta_{field}",
        f"io_task_bits_snpHitReleaseMeta_{field}",
    )
    for alias in aliases:
        if alias in mapping:
            value = mapping[alias]
            return None if value is None else int(value)
    return None


def _check_uint(name: str, value: Any, width: int) -> int:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")
    return value


def _validate_packet(mapping: Mapping[str, int], label: str) -> None:
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{label} must be a field mapping")
    for name, width in _INPUT_WIDTHS.items():
        if name in mapping:
            _check_uint(f"{label}.{name}", mapping[name], width)


def _validate_task(task: Mapping[str, int]) -> None:
    if not isinstance(task, Mapping):
        raise TypeError("task snapshot must be a field mapping")
    for canonical, width in _TASK_WIDTHS.items():
        value = _field(task, canonical)
        if value is not None:
            _check_uint(f"task.{canonical}", value, width)


def _visible_task_fields(task: Mapping[str, int] | None) -> tuple[Any, ...]:
    if task is None:
        return ()
    names = (
        "tag",
        "set",
        "off",
        "chi_opcode",
        "src_id",
        "txn_id",
        "fwd_nid",
        "fwd_txn_id",
        "ret_to_src",
        "trace_tag",
        "hit",
    )
    return tuple(_field(task, name) for name in names)


def _address_region(address: int) -> str:
    if address == 0:
        return "zero"
    if address == (1 << 45) - 1:
        return "all_ones"
    if address & 0b11_000:
        return "addr_4_3_bits"
    if address & 0b111:
        return "off_bits"
    if address & (((1 << 10) - 1) << 5):
        return "set_bits"
    if address & (((1 << 30) - 1) << 15):
        return "tag_bits"
    return "zero"


# Formal behavior-family covergroups.  Every description retains the exact
# checkpoint and scenario identifiers used by the verification specification.
QUEUE = CoverGroupDef(
    "G-QUEUE",
    (
        _point(
            "handoff",
            ("idle", "accepted", "target_wait", "blocked_wait", "delivered"),
            "C-HANDOFF C-QUEUE | S-HANDOFF-EDGE S-HANDOFF-WAIT | real rising-edge handshake snapshot",
        ),
        _point(
            "occupancy",
            (0, 1, 2),
            "C-QUEUE | S-QUEUE-EDGE S-QUEUE-WRAP | independent pre-edge accepted-but-undelivered count",
        ),
        _point(
            "source_valid",
            (0, 1),
            "C-QUEUE | S-QUEUE-EDGE | sampled io_rxsnp_valid before the rise",
        ),
        _point(
            "target_ready",
            (0, 1),
            "C-QUEUE C-HANDOFF | S-QUEUE-EDGE S-HANDOFF-WAIT | sampled io_task_ready before the rise",
        ),
        _point(
            "boundary_event",
            ("empty_idle", "empty_accept", "single_exchange", "full_wait", "full_deliver"),
            "C-QUEUE | S-QUEUE-EDGE | independently checked pre-edge occupancy and both handshakes",
        ),
        _point(
            "order",
            (
                "saved_head_during_stall",
                "idle_payload_ignored",
                "ordered_wrap_and_drain",
                "partial_identity_preserved",
            ),
            "C-QUEUE C-FIELDS | S-QUEUE-WRAP S-FIELDS-SAVE | checked FIFO identity and payload ownership",
        ),
        _point(
            "terminal",
            ("drained", "quiet"),
            "C-HANDOFF C-QUEUE | completion ledger plus trailing quiet window",
        ),
    ),
    crosses=(
        CrossDef(
            "occupancy_source_target",
            ("occupancy", "source_valid", "target_ready"),
            description="C-QUEUE | S-QUEUE-EDGE | all 12 pre-edge port and occupancy combinations",
        ),
    ),
)

BLOCK = CoverGroupDef(
    "G-BLOCK",
    (
        _point(
            "block_mask",
            (1, 2, 3, 4, 5, 6, 7),
            "C-BLOCK | S-BLOCK-REQ S-BLOCK-REPL S-BLOCK-CMO S-BLOCK-OVERLAP | request=1 replacement=2 CMO=4",
        ),
        _point(
            "slot_boundary",
            BOUNDARY_SLOTS,
            "C-BLOCK | S-BLOCK-REQ S-BLOCK-OVERLAP | compared slots 0, 7 and 15",
        ),
        _point(
            "target_ready",
            (0, 1),
            "C-BLOCK C-HANDOFF | S-BLOCK-OVERLAP S-HANDOFF-WAIT | target permission during blocked wait",
        ),
        _point(
            "wait",
            (
                "empty",
                "target_backpressure",
                "blocked",
                "blocked_backpressure",
                "partial_release",
                "full_release",
                "accepted_while_blocked",
            ),
            "C-BLOCK C-HANDOFF | S-HANDOFF-WAIT S-BLOCK-OVERLAP | checked cause and release of no-delivery edges",
        ),
        _point(
            "request_release",
            ("grantfirst", "alias_no_probe", "block_refill", "release_ack", "will_free"),
            "C-BLOCK | S-BLOCK-REQ | exercised request blocker and release components",
        ),
        _point(
            "previous_repl",
            (0, 1),
            "C-BLOCK | S-BLOCK-REPL | checker-owned previous-edge H_block sample",
        ),
        _point(
            "current_repl",
            (0, 1),
            "C-BLOCK | S-BLOCK-REPL | current w_replResp sampled before the edge",
        ),
        _point(
            "cmo_release",
            ("release_one", "probe_last_zero", "cmo_meta_w_zero", "will_free"),
            "C-BLOCK | S-BLOCK-CMO | exercised CMO blocker release components",
        ),
        _point(
            "cmo_negative",
            ("dir_hit_zero", "meta_state_zero", "cmo_resp_one"),
            "C-BLOCK | S-BLOCK-CMO | negative controls that must not form B_cmo",
        ),
        _point(
            "address_match",
            ("req_match", "req_miss", "meta_match", "meta_miss", "cmo_other_line"),
            "C-BLOCK | S-BLOCK-REQ S-BLOCK-REPL S-BLOCK-CMO | checked set/tag matching and CMO address independence",
        ),
    ),
    crosses=(
        CrossDef(
            "blockers_target_ready",
            ("block_mask", "target_ready"),
            description="C-BLOCK C-HANDOFF | S-BLOCK-OVERLAP | each blocker combination with both target permissions",
        ),
        CrossDef(
            "replacement_history",
            ("previous_repl", "current_repl"),
            description="C-BLOCK | S-BLOCK-REPL | all four previous/current w_replResp combinations",
        ),
    ),
)

RELEASE = CoverGroupDef(
    "G-RELEASE",
    (
        _point(
            "release_mode",
            ("no_hit", "single_hit"),
            "C-RELEASE | S-RELEASE-NOHIT S-RELEASE-SINGLE | checked hit bit at a real task delivery",
        ),
        _point(
            "hit_slot",
            tuple(range(SLOT_COUNT)),
            "C-RELEASE | S-RELEASE-SINGLE | every slot 0..15 checked as a unique single hit",
        ),
        _point(
            "no_hit_slot15",
            ("sentinel_15_clean",),
            "C-RELEASE | S-RELEASE-NOHIT | hit=0 and index=15 distinguished from slot-15 hit",
        ),
        _point(
            "boundary_slot",
            BOUNDARY_SLOTS,
            "C-RELEASE | S-RELEASE-SINGLE | boundary single-hit slots",
        ),
        _point(
            "direction",
            ("clean", "inval"),
            "C-RELEASE | S-RELEASE-SINGLE | independently checked ToClean/ToInval result",
        ),
        _point(
            "with_data",
            (0, 1),
            "C-RELEASE | S-RELEASE-SINGLE | independently checked WithData result",
        ),
        _point(
            "release_history_previous",
            (0, 1),
            "C-RELEASE | S-RELEASE-HISTORY | checker-owned previous-edge H_nest sample",
        ),
        _point(
            "release_history_current",
            (0, 1),
            "C-RELEASE | S-RELEASE-HISTORY | current w_replResp sampled before the edge",
        ),
        _point(
            "metadata_probe",
            (
                "all_zero",
                "dirty",
                "state_low",
                "state_high",
                "clients",
                "alias_low",
                "alias_high",
                "prefetch",
                "prefetch_src_low",
                "prefetch_src_high",
                "accessed",
                "tag_err",
                "data_err",
                "cdp_depth_low",
                "cdp_depth_high",
                "all_ones",
            ),
            "C-RELEASE | S-RELEASE-SINGLE | single-field and width-boundary probes across all ten metadata groups",
        ),
        _point(
            "error_pair",
            ("00", "01", "10", "11"),
            "C-ERROR | S-ERROR-SINGLE S-ERROR-MASK | exact delivered tagErr/dataErr pair",
        ),
        _point(
            "error_context",
            (
                "clean_no_hit",
                "matched_hit",
                "valid_mismatch_masked",
                "invalid_slot_masked",
                "blocked_wait_no_consume",
                "released_after_block",
            ),
            "C-ERROR C-BLOCK | S-ERROR-MASK | checked masking and wait/delivery qualification",
        ),
    ),
    crosses=(
        CrossDef(
            "boundary_direction_data",
            ("boundary_slot", "direction", "with_data"),
            description="C-RELEASE | S-RELEASE-SINGLE | both directions and data hints at slots 0, 7 and 15",
        ),
        CrossDef(
            "release_history",
            ("release_history_previous", "release_history_current"),
            description="C-RELEASE | S-RELEASE-HISTORY | all four H_nest/w_replResp transitions",
        ),
    ),
)

MAP = CoverGroupDef(
    "G-MAP",
    (
        _point(
            "saved_field",
            SAVED_FIELDS,
            "C-FIELDS C-ADDRESS | S-FIELDS-SAVE S-ADDRESS-MAP | each independently compared saved input field",
        ),
        _point(
            "derived_field",
            DERIVED_FIELDS,
            "C-ADDRESS | S-ADDRESS-MAP | independently compared tag/set/off/chiOpcode mapping",
        ),
        _point(
            "identity_field",
            IDENTITY_FIELDS,
            "C-FIELDS C-ADDRESS | S-FIELDS-SAVE S-ADDRESS-MAP | each independently compared message identity field",
        ),
        _point(
            "address_region",
            ("zero", "all_ones", "tag_bits", "set_bits", "off_bits", "addr_4_3_bits"),
            "C-ADDRESS | S-ADDRESS-MAP | boundary and single-field address probes, including local addr[4:3] observation",
        ),
        _point(
            "opcode_probe",
            (0, 7, 8, 9, 31),
            "C-ADDRESS | S-ADDRESS-MAP | local zero-extension probes; protocol legality remains O-PROTOCOL",
        ),
        _point(
            "ret_to_src",
            (0, 1),
            "C-FIELDS | S-FIELDS-SAVE | independently compared saved retToSrc bit",
        ),
        _point(
            "trace_tag",
            (0, 1),
            "C-FIELDS | S-FIELDS-SAVE | independently compared saved traceTag bit",
        ),
        _point(
            "head_preservation",
            ("target_wait", "blocked_wait"),
            "C-FIELDS C-HANDOFF | S-FIELDS-SAVE S-HANDOFF-WAIT | old head fields retained while delivery is denied",
        ),
        _point(
            "omitted_attribute_local",
            OMITTED_ATTRIBUTES,
            "C-FIELDS | S-FIELDS-OMIT | local pair shows no task output field; O-PROTOCOL/O-PARENT-CONSUME stay open",
        ),
        _point(
            "addr_4_3_local_invariance",
            ("visible_fields_unchanged",),
            "C-ADDRESS | S-ADDRESS-MAP | local visible mapping unchanged by addr[4:3]; parent route semantics stay open",
        ),
    ),
    crosses=(
        CrossDef(
            "control_bits",
            ("ret_to_src", "trace_tag"),
            description="C-FIELDS | S-FIELDS-SAVE | all four independently compared control-bit combinations",
        ),
    ),
)

RESET = CoverGroupDef(
    "G-RESET",
    (
        _point(
            "occupancy",
            (0, 1, 2),
            "C-RESET | S-RESET-QUEUE | independent pending count immediately before reset assertion",
        ),
        _point(
            "pulse",
            ("no_rise", "crosses_rise"),
            "C-RESET | S-RESET-QUEUE | reset assertion without or with a sampled rising edge",
        ),
        _point(
            "outcome",
            (
                "empty_observed",
                "pending_cancelled",
                "new_identity_delivered",
                "reset_hold_no_business_event",
                "old_identity_not_replayed",
                "quiet_window",
            ),
            "C-RESET | S-RESET-QUEUE S-RESET-HISTORY S-RESET-RAM | checked cancellation, recovery and quiet state",
        ),
        _point(
            "history_previous",
            (0, 1),
            "C-RESET | S-RESET-HISTORY | seeded history carried into the first post-reset opportunity",
        ),
        _point(
            "history_current",
            (0, 1),
            "C-RESET | S-RESET-HISTORY | current w_replResp during the post-reset opportunity",
        ),
        _point(
            "history_effect",
            (
                "first_edge_old_history",
                "next_edge_new_history",
                "replacement_wait",
                "nested_delivery",
            ),
            "C-RESET C-BLOCK C-RELEASE | S-RESET-HISTORY | checked first-edge and next-edge history phase",
        ),
        _point(
            "ram_external",
            ("empty_no_task", "new_identity_readback"),
            "C-RESET | S-RESET-RAM | externally visible empty state and new-identity readback only",
        ),
    ),
    crosses=(
        CrossDef(
            "occupancy_pulse",
            ("occupancy", "pulse"),
            description="C-RESET | S-RESET-QUEUE | empty/single/full reset states with and without a clock rise",
        ),
        CrossDef(
            "reset_history_transition",
            ("history_previous", "history_current"),
            description="C-RESET | S-RESET-HISTORY | four seeded/current history combinations after reset",
        ),
    ),
)

# Auxiliary groups are intentionally capture=False.  They provide local
# diagnostic assertions for structurally reachable multi-hit behavior without
# crediting the unresolved O-MSHR or O-PARENT-CONSUME obligations.
MULTI_HIT_DIAGNOSTIC = CoverGroupDef(
    "COV-RELEASE-MULTI",
    (
        _point(
            "cardinality",
            (2, 3),
            "S-RELEASE-MULTI S-ERROR-MULTI | isolated structural multi-hit sample; production legality remains open",
        ),
        _point(
            "lowest_index",
            (0,),
            "S-RELEASE-MULTI | independently compared lowest matching slot",
        ),
        _point(
            "metadata_or",
            (1,),
            "S-RELEASE-MULTI | independently compared bitwise OR of all ten metadata groups",
        ),
        _point(
            "direction_or",
            (1,),
            "S-RELEASE-MULTI | independently compared merged direction and data flags",
        ),
        _point(
            "error_or",
            (1,),
            "S-ERROR-MULTI | independently compared bitwise OR of tagErr/dataErr",
        ),
        _point(
            "delivery",
            ("diagnostic_delivered",),
            "S-RELEASE-MULTI S-ERROR-MULTI | one real diagnostic task handshake",
        ),
    ),
    crosses=(
        CrossDef(
            "multi_structure",
            ("cardinality", "lowest_index", "metadata_or", "direction_or", "error_or"),
            description="S-RELEASE-MULTI S-ERROR-MULTI | same delivery checks all structural OR obligations",
        ),
    ),
)

FORMAL_GROUPS = (QUEUE, BLOCK, RELEASE, MAP, RESET)
AUXILIARY_GROUPS = (MULTI_HIT_DIAGNOSTIC,)

# Kept beside the model so stage reviews can distinguish open responsibilities
# from locally reachable coverage bins.
OPEN_RESPONSIBILITIES = {
    "O-QUEUE-CONTRACT": ("S-QUEUE-CONTRACT", "S-QUEUE-PRODUCER-POLICY"),
    "O-PROTOCOL": ("S-PROTOCOL-DOMAIN", "S-PRODUCER-LEGALITY"),
    "O-MSHR": ("S-MSHR-LIFECYCLE", "S-MSHR-OWNER"),
    "O-RESET-SYSTEM": ("S-RESET-SYSTEM", "S-SYSTEM-RESET-OWNER"),
    "O-PARENT-CONSUME": ("S-PARENT-CONSUME", "S-CHI-END-TO-END"),
}

# Checkpoint-to-implementation traceability for all 13 design checkpoints.
# An open checkpoint deliberately has no formal group or sample admission:
# external evidence is required before any behavior can be credited.
CHECKPOINT_COVERAGE = {
    "C-HANDOFF": ("G-QUEUE", ("sample_edge", "sample_terminal"), "active"),
    "C-QUEUE": ("G-QUEUE", ("sample_edge", "sample_pair", "sample_terminal"), "active"),
    "C-FIELDS": ("G-MAP", ("sample_edge", "sample_pair"), "active"),
    "C-BLOCK": ("G-BLOCK", ("sample_edge",), "active"),
    "C-RELEASE": ("G-RELEASE", ("sample_edge",), "active"),
    "C-ERROR": ("G-RELEASE", ("sample_edge",), "active"),
    "C-ADDRESS": ("G-MAP", ("sample_edge", "sample_pair"), "active"),
    "C-RESET": ("G-RESET", ("sample_reset", "sample_reset_recovery", "sample_terminal"), "active"),
    "C-QUEUE-CONTRACT": (
        None,
        (),
        "open: requires versioned producer/queue handshake, credit and progress contract",
    ),
    "C-PROTOCOL-DOMAIN": (
        None,
        (),
        "open: requires CHI/protocol excerpt and producer reachability evidence",
    ),
    "C-MSHR-LIFECYCLE": (
        None,
        (),
        "open: requires MSHRCtl state-transition, uniqueness and reuse contract",
    ),
    "C-RESET-SYSTEM": (
        None,
        (),
        "open: requires platform reset isolation and parent in-flight transaction contract",
    ),
    "C-PARENT-CONSUME": (
        None,
        (),
        "open: requires RequestArb/MainPipe capture and end-to-end response evidence",
    ),
}

# Requirement-to-coverage traceability.  The open requirements intentionally
# map to no formal group: their next action is external evidence, not a bin.
REQUIREMENT_COVERAGE = {
    "R-HANDOFF": (
        "G-QUEUE",
        ("C-HANDOFF",),
        ("S-HANDOFF-EDGE", "S-HANDOFF-WAIT"),
    ),
    "R-QUEUE": (
        "G-QUEUE",
        ("C-QUEUE",),
        ("S-QUEUE-EDGE", "S-QUEUE-WRAP"),
    ),
    "R-FIELDS": (
        "G-MAP",
        ("C-FIELDS",),
        ("S-FIELDS-SAVE", "S-FIELDS-OMIT"),
    ),
    "R-BLOCK": (
        "G-BLOCK",
        ("C-BLOCK",),
        ("S-BLOCK-REQ", "S-BLOCK-REPL", "S-BLOCK-CMO", "S-BLOCK-OVERLAP"),
    ),
    "R-RELEASE": (
        "G-RELEASE",
        ("C-RELEASE",),
        ("S-RELEASE-NOHIT", "S-RELEASE-SINGLE", "S-RELEASE-HISTORY", "S-RELEASE-MULTI"),
    ),
    "R-ERROR": (
        "G-RELEASE",
        ("C-ERROR",),
        ("S-ERROR-SINGLE", "S-ERROR-MASK", "S-ERROR-MULTI"),
    ),
    "R-ADDRESS": (
        "G-MAP",
        ("C-ADDRESS",),
        ("S-ADDRESS-MAP",),
    ),
    "R-RESET": (
        "G-RESET",
        ("C-RESET",),
        ("S-RESET-QUEUE", "S-RESET-HISTORY", "S-RESET-RAM"),
    ),
    "O-QUEUE-CONTRACT": (
        None,
        ("C-QUEUE-CONTRACT",),
        ("S-QUEUE-CONTRACT", "S-QUEUE-PRODUCER-POLICY"),
    ),
    "O-PROTOCOL": (
        None,
        ("C-PROTOCOL-DOMAIN",),
        ("S-PROTOCOL-DOMAIN", "S-PRODUCER-LEGALITY"),
    ),
    "O-MSHR": (
        None,
        ("C-MSHR-LIFECYCLE",),
        ("S-MSHR-LIFECYCLE", "S-MSHR-OWNER"),
    ),
    "O-RESET-SYSTEM": (
        None,
        ("C-RESET-SYSTEM",),
        ("S-RESET-SYSTEM", "S-SYSTEM-RESET-OWNER"),
    ),
    "O-PARENT-CONSUME": (
        None,
        ("C-PARENT-CONSUME",),
        ("S-PARENT-CONSUME", "S-CHI-END-TO-END"),
    ),
}


def instantiate_groups(*, capture: bool = True) -> dict[str, Any]:
    """Instantiate fresh formal groups for one real DUT execution."""
    prefix = "rxsnp" if capture else "rxsnp.selftest"
    return {
        definition.name: definition.instantiate(
            f"{prefix}.{definition.name}", capture=capture
        )
        for definition in FORMAL_GROUPS
    }


@dataclass(frozen=True)
class SlotObservation:
    """One checked slot stimulus and its independently tracked history."""

    index: int
    valid: bool = False
    request_match: bool = False
    metadata_match: bool = False
    previous_repl: int = 0
    current_repl: int = 0
    probe_last: int = 0
    release_ack: int = 0
    will_free: int = 0
    grant_first: int = 0
    alias_task: int = 0
    block_refill: int = 0
    dir_hit: int = 0
    cmo_resp: int = 0
    release: int = 0
    cmo_meta_w: int = 0
    meta_state: int = 0
    tag_err: int = 0
    data_err: int = 0
    cmo_due: frozenset[str] = frozenset()

    def __post_init__(self):
        if type(self.index) is not int or not 0 <= self.index < SLOT_COUNT:
            raise ValueError(f"slot index must be in 0..15, got {self.index!r}")
        if type(self.valid) is not bool:
            raise TypeError("slot valid must be boolean")
        for name in (
            "request_match",
            "metadata_match",
            "previous_repl",
            "current_repl",
            "probe_last",
            "release_ack",
            "will_free",
            "grant_first",
            "alias_task",
            "block_refill",
            "dir_hit",
            "cmo_resp",
            "release",
            "cmo_meta_w",
            "meta_state",
            "tag_err",
            "data_err",
        ):
            value = getattr(self, name)
            if type(value) not in (bool, int):
                raise TypeError(f"slot {name} must be boolean or integer")
            if int(value) not in (0, 1, 2, 3):
                raise ValueError(f"slot {name} is outside its observed range: {value!r}")
        object.__setattr__(self, "cmo_due", frozenset(self.cmo_due))


@dataclass(frozen=True)
class CheckedEdge:
    """One monitor snapshot admitted only after checker comparisons succeed.

    ``checks`` contains checkpoint IDs successfully compared on this edge.
    ``checked_fields`` names only fields independently compared on this edge.
    ``pending`` is the checker's pre-edge FIFO ledger.  ``source``/``head`` are
    accepted input snapshots; ``raw_source`` may carry the idle wire payload so
    the model can prove that changing it did not overwrite a stored head.
    """

    cycle: int
    checks: frozenset[str]
    reset: bool
    source_valid: bool
    source_ready: bool
    target_valid: bool
    target_ready: bool
    pending: tuple[Hashable, ...] = ()
    accepted: Hashable | None = None
    delivered: Hashable | None = None
    source: Mapping[str, int] | None = None
    raw_source: Mapping[str, int] | None = None
    head: Mapping[str, int] | None = None
    task: Mapping[str, int] | None = None
    block_mask: int = 0
    previous_repl: int | None = None
    current_repl: int | None = None
    slot: SlotObservation | None = None
    slot_gate: str | None = None
    hit_slots: tuple[int, ...] = ()
    checked_fields: frozenset[str] = frozenset()
    metadata_fields: frozenset[str] = frozenset()
    error_context: str | None = None
    diagnostic_checks: frozenset[str] = frozenset()
    diagnostic: bool = False

    def __post_init__(self):
        object.__setattr__(self, "checks", frozenset(self.checks))
        object.__setattr__(self, "pending", tuple(self.pending))
        object.__setattr__(self, "hit_slots", tuple(sorted(set(self.hit_slots))))
        object.__setattr__(self, "checked_fields", frozenset(self.checked_fields))
        object.__setattr__(self, "metadata_fields", frozenset(self.metadata_fields))
        object.__setattr__(self, "diagnostic_checks", frozenset(self.diagnostic_checks))
        if type(self.diagnostic) is not bool:
            raise TypeError("diagnostic must be boolean")


@dataclass(frozen=True)
class Terminal:
    """Closed identity ledger and trailing quiet window after a scenario."""

    accepted: tuple[Hashable, ...]
    delivered: tuple[Hashable, ...]
    cancelled: tuple[Hashable, ...]
    quiet_cycles: int
    required_quiet_cycles: int
    diagnostic: bool = False
    old_identity_replayed: bool = False

    def validate(self) -> None:
        accepted = set(self.accepted)
        delivered = set(self.delivered)
        cancelled = set(self.cancelled)
        if (
            len(accepted) != len(self.accepted)
            or len(delivered) != len(self.delivered)
            or len(cancelled) != len(self.cancelled)
            or delivered & cancelled
            or delivered | cancelled != accepted
            or self.delivered != tuple(uid for uid in self.accepted if uid not in cancelled)
            or not 0 < self.required_quiet_cycles <= self.quiet_cycles
        ):
            raise ValueError(
                "coverage requires a closed, ordered ledger and the checked quiet window"
            )


@dataclass(frozen=True)
class CheckedReset:
    """Evidence from the settled reset window and its local cancellation."""

    cycle: int
    occupancy: int
    rising_edges: int
    pending: tuple[Hashable, ...]
    cancelled: tuple[Hashable, ...]
    reset_level: bool
    source_valid: bool
    source_ready: bool
    target_valid: bool
    target_ready: bool
    diagnostic: bool = False
    old_identity_replayed: bool = False

    def __post_init__(self):
        object.__setattr__(self, "pending", tuple(self.pending))
        object.__setattr__(self, "cancelled", tuple(self.cancelled))

    def phase_values(self) -> dict[str, Any]:
        if (
            not self.reset_level
            or self.source_valid
            or self.target_valid
            or self.target_ready
            or self.pending != self.cancelled
            or self.occupancy != len(self.pending)
            or not 0 <= self.occupancy <= 2
            or self.rising_edges < 0
        ):
            raise ValueError("missing settled reset empty-state or cancellation evidence")
        return {
            "occupancy": self.occupancy,
            "pulse": "crosses_rise" if self.rising_edges else "no_rise",
        }


class RxsnpCoverage:
    """One coverage sampler per DUT execution.

    Register ``execution_groups`` with the Toffee execution and invoke the
    sampling method only after the checker has completed the named comparison.
    """

    def __init__(self, *, capture: bool = True):
        self._groups = instantiate_groups(capture=capture)
        self._diagnostics = {
            definition.name: definition.instantiate(
                f"rxsnp.diagnostic.{definition.name}", capture=False
            )
            for definition in (*FORMAL_GROUPS, *AUXILIARY_GROUPS)
        }
        self._previous: CheckedEdge | None = None
        self._last_cycle = -1
        self._released_head: Hashable | None = None
        self._map_waits: dict[Hashable, set[str]] = {}

    @property
    def execution_groups(self) -> tuple[Any, ...]:
        return tuple(self._groups.values())

    def diagnostic_report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self._diagnostics.items()}

    def _sample(self, definition: CoverGroupDef, *, diagnostic: bool = False, **values):
        groups = self._diagnostics if diagnostic else self._groups
        sample = {point.name: values.get(point.name) for point in definition.points}
        groups[definition.name].sample(sample)

    @staticmethod
    def _validate_edge(edge: CheckedEdge) -> None:
        if type(edge.cycle) is not int or edge.cycle < 0:
            raise ValueError("coverage edge cycle must be a non-negative integer")
        if edge.reset:
            if edge.accepted is not None or edge.delivered is not None:
                raise ValueError("reset cannot create a coverage handoff")
            return
        if len(edge.pending) > 2:
            raise ValueError("RXSNP capacity is two entries")
        if (edge.source_valid and edge.source_ready) != (edge.accepted is not None):
            raise ValueError("accepted UID disagrees with the source handshake")
        if (edge.target_valid and edge.target_ready) != (edge.delivered is not None):
            raise ValueError("delivered UID disagrees with the target handshake")
        if edge.delivered is not None and (
            not edge.pending or edge.delivered != edge.pending[0]
        ):
            raise ValueError("delivery does not match the pre-edge ledger head")
        if not 0 <= edge.block_mask <= 7:
            raise ValueError("block_mask must encode request=1, replacement=2 and CMO=4")
        if "C-BLOCK" in edge.checks and edge.block_mask and edge.target_valid:
            raise ValueError("a checked blocked head cannot present io_task_valid")
        if edge.source_valid and edge.source is None:
            raise ValueError("valid source requires the accepted input snapshot")
        if edge.pending and edge.head is None:
            raise ValueError("pending queue requires the accepted head snapshot")
        if edge.source is not None:
            _validate_packet(edge.source, "source")
        if edge.raw_source is not None:
            _validate_packet(edge.raw_source, "raw_source")
        if edge.head is not None:
            _validate_packet(edge.head, "head")
        if edge.task is not None:
            _validate_task(edge.task)
        if any(index not in range(SLOT_COUNT) for index in edge.hit_slots):
            raise ValueError("hit slot index must be in 0..15")
        if len(edge.hit_slots) > 1 and not edge.diagnostic:
            raise ValueError("multiple hit slots require isolated diagnostic coverage")
        if "C-RELEASE" in edge.checks and edge.delivered is not None and edge.task is not None:
            hit = _field(edge.task, "hit")
            if hit is None:
                raise ValueError("checked release delivery requires the hit bit")
            if bool(hit) != bool(edge.hit_slots):
                raise ValueError("release hit bit disagrees with the checked matching slots")
            if not hit:
                if any(
                    _field(edge.task, name) not in (None, 0)
                    for name in ("to_inval", "to_clean", "with_data")
                ):
                    raise ValueError("no-hit delivery cannot carry release direction or data flags")
            else:
                if edge.hit_slots and edge.hit_slots[0] != _field(edge.task, "slot"):
                    raise ValueError("release index disagrees with the checked matching slot")
                to_inval = _field(edge.task, "to_inval")
                to_clean = _field(edge.task, "to_clean")
                if (
                    len(edge.hit_slots) <= 1
                    and to_inval is not None
                    and to_clean is not None
                    and (to_inval ^ to_clean) != 1
                ):
                    raise ValueError(
                        "single-hit delivery must select exactly one direction"
                    )

    def sample_edge(self, edge: CheckedEdge) -> None:
        """Sample one checked rising-edge snapshot in increasing clock order."""
        self._validate_edge(edge)
        if edge.cycle <= self._last_cycle:
            raise ValueError("coverage edge was replayed or arrived out of order")
        self._last_cycle = edge.cycle
        previous = self._previous
        self._previous = None if edge.reset else edge
        if previous is not None and previous.cycle + 1 != edge.cycle:
            previous = None
        if edge.reset:
            self._released_head = None
            self._map_waits.clear()
            return

        self._sample_queue(edge, previous)
        self._sample_block(edge, previous)
        self._sample_release(edge)
        self._sample_map(edge)

        if edge.delivered is not None and edge.delivered == self._released_head:
            self._sample(
                BLOCK,
                diagnostic=edge.diagnostic,
                wait="full_release",
            )
            self._released_head = None

    def _sample_queue(self, edge: CheckedEdge, previous: CheckedEdge | None) -> None:
        diag = edge.diagnostic
        if "C-HANDOFF" in edge.checks:
            if not edge.pending and not edge.target_valid and edge.target_ready:
                self._sample(QUEUE, diagnostic=diag, handoff="idle")
            if edge.accepted is not None:
                self._sample(QUEUE, diagnostic=diag, handoff="accepted")
            if edge.pending and edge.target_valid and not edge.target_ready:
                self._sample(QUEUE, diagnostic=diag, handoff="target_wait")
            if edge.pending and edge.block_mask and not edge.target_valid:
                self._sample(QUEUE, diagnostic=diag, handoff="blocked_wait")
            if edge.delivered is not None:
                self._sample(QUEUE, diagnostic=diag, handoff="delivered")

        if "C-QUEUE" not in edge.checks:
            return
        occupancy = len(edge.pending)
        values = {
            "occupancy": occupancy,
            "source_valid": int(edge.source_valid),
            "target_ready": int(edge.target_ready),
        }
        self._sample(QUEUE, diagnostic=diag, **values)
        if "C-HANDOFF" in edge.checks:
            keys = (occupancy, edge.accepted is not None, edge.delivered is not None)
            event = {
                (0, False, False): "empty_idle",
                (0, True, False): "empty_accept",
                (1, True, True): "single_exchange",
                (2, False, True): "full_deliver",
            }.get(keys)
            if occupancy == 2 and edge.source_valid and not edge.source_ready and not edge.target_ready:
                event = "full_wait"
            if event is not None:
                self._sample(QUEUE, diagnostic=diag, boundary_event=event)

        if (
            previous is not None
            and previous.pending[:1] == edge.pending[:1]
            and edge.pending
            and edge.target_valid
            and not edge.target_ready
            and not edge.source_valid
            and previous.raw_source is not None
            and edge.raw_source is not None
            and previous.raw_source != edge.raw_source
        ):
            self._sample(QUEUE, diagnostic=diag, order="saved_head_during_stall")
            self._sample(QUEUE, diagnostic=diag, order="idle_payload_ignored")

    def _sample_block(self, edge: CheckedEdge, previous: CheckedEdge | None) -> None:
        if "C-BLOCK" not in edge.checks:
            return
        diag = edge.diagnostic
        if not edge.pending and edge.target_ready and not edge.target_valid:
            self._sample(BLOCK, diagnostic=diag, wait="empty")
        if edge.pending and edge.target_valid and not edge.target_ready and not edge.block_mask:
            self._sample(BLOCK, diagnostic=diag, wait="target_backpressure")

        if edge.pending and edge.block_mask:
            wait = "blocked" if edge.target_ready else "blocked_backpressure"
            self._sample(
                BLOCK,
                diagnostic=diag,
                wait=wait,
                block_mask=edge.block_mask,
                target_ready=int(edge.target_ready),
            )
            if edge.accepted is not None:
                self._sample(BLOCK, diagnostic=diag, wait="accepted_while_blocked")

        if previous is not None and previous.pending[:1] == edge.pending[:1] and edge.pending:
            old_mask = previous.block_mask
            if old_mask:
                if not edge.block_mask:
                    if edge.delivered is not None:
                        self._sample(BLOCK, diagnostic=diag, wait="full_release")
                    elif edge.target_valid and not edge.target_ready:
                        self._released_head = edge.pending[0]
                elif (
                    edge.target_valid is False
                    and edge.block_mask != old_mask
                    and edge.block_mask & old_mask == edge.block_mask
                ):
                    self._sample(BLOCK, diagnostic=diag, wait="partial_release")

        slot = edge.slot
        if edge.pending and slot is not None:
            if slot.index in BOUNDARY_SLOTS:
                self._sample(BLOCK, diagnostic=diag, slot_boundary=slot.index)
            if edge.slot_gate == "request":
                self._sample(
                    BLOCK,
                    diagnostic=diag,
                    address_match="req_match" if slot.request_match else "req_miss",
                )
                components = {
                    "grantfirst": slot.grant_first,
                    "alias_no_probe": slot.alias_task and not slot.probe_last,
                    "block_refill": slot.block_refill,
                    "release_ack": slot.release_ack,
                    "will_free": slot.will_free,
                }
                for name, active in components.items():
                    if active:
                        self._sample(BLOCK, diagnostic=diag, request_release=name)
            elif edge.slot_gate == "replacement":
                self._sample(
                    BLOCK,
                    diagnostic=diag,
                    address_match="meta_match" if slot.metadata_match else "meta_miss",
                )
            elif edge.slot_gate == "cmo":
                if not slot.metadata_match:
                    self._sample(BLOCK, diagnostic=diag, address_match="cmo_other_line")
                if edge.block_mask & 4:
                    cmo_components = {
                        "release_one": slot.release,
                        "probe_last_zero": not slot.probe_last,
                        "cmo_meta_w_zero": not slot.cmo_meta_w,
                        "will_free": slot.will_free,
                    }
                    for name, active in cmo_components.items():
                        if active:
                            self._sample(BLOCK, diagnostic=diag, cmo_release=name)
                negatives = {
                    "dir_hit_zero": not slot.dir_hit,
                    "meta_state_zero": slot.meta_state == 0,
                    "cmo_resp_one": slot.cmo_resp,
                }
                for name, active in negatives.items():
                    if active:
                        self._sample(BLOCK, diagnostic=diag, cmo_negative=name)

        if edge.previous_repl is not None and edge.current_repl is not None:
            if edge.previous_repl not in (0, 1) or edge.current_repl not in (0, 1):
                raise ValueError("w_replResp history samples must be single bits")
            self._sample(
                BLOCK,
                diagnostic=diag,
                previous_repl=edge.previous_repl,
                current_repl=edge.current_repl,
            )

    def _sample_release(self, edge: CheckedEdge) -> None:
        diag = edge.diagnostic
        if (
            edge.pending
            and edge.delivered is None
            and edge.error_context is not None
        ):
            if "C-BLOCK" not in edge.checks:
                raise ValueError("blocked error-context coverage requires a checked blocker")
            self._sample(RELEASE, diagnostic=diag, error_context=edge.error_context)
            return
        if "C-RELEASE" not in edge.checks and "C-ERROR" not in edge.checks:
            return
        if edge.previous_repl is not None and edge.current_repl is not None:
            if edge.previous_repl not in (0, 1) or edge.current_repl not in (0, 1):
                raise ValueError("release history samples must be single bits")
            self._sample(
                RELEASE,
                diagnostic=diag,
                release_history_previous=edge.previous_repl,
                release_history_current=edge.current_repl,
            )
        if edge.delivered is None or edge.task is None:
            return

        hit = _field(edge.task, "hit")
        if hit is None:
            raise ValueError("release coverage requires the checked hit bit")
        if hit:
            if len(edge.hit_slots) != 1 and not diag:
                raise ValueError("formal release coverage requires exactly one hit slot")
            self._sample(RELEASE, diagnostic=diag, release_mode="single_hit")
            if len(edge.hit_slots) == 1:
                slot_index = edge.hit_slots[0]
                self._sample(RELEASE, diagnostic=diag, hit_slot=slot_index)
                if slot_index in BOUNDARY_SLOTS:
                    direction = "clean" if _field(edge.task, "to_clean") else "inval"
                    with_data = _field(edge.task, "with_data")
                    if with_data not in (0, 1):
                        raise ValueError("hit delivery requires a checked with_data bit")
                    self._sample(
                        RELEASE,
                        diagnostic=diag,
                        boundary_slot=slot_index,
                        direction=direction,
                        with_data=with_data,
                    )
        else:
            self._sample(RELEASE, diagnostic=diag, release_mode="no_hit")
            if _field(edge.task, "slot") == 15:
                self._sample(RELEASE, diagnostic=diag, no_hit_slot15="sentinel_15_clean")

        if "C-RELEASE" in edge.checks:
            self._sample_release_metadata(edge)
        if "C-ERROR" in edge.checks:
            tag_err = _field(edge.task, "tag_err")
            data_err = _field(edge.task, "data_err")
            if tag_err not in (0, 1) or data_err not in (0, 1):
                raise ValueError("checked error delivery requires tagErr and dataErr")
            self._sample(
                RELEASE,
                diagnostic=diag,
                error_pair=f"{tag_err}{data_err}",
            )
        if edge.error_context is not None:
            self._sample(RELEASE, diagnostic=diag, error_context=edge.error_context)

    def _sample_release_metadata(self, edge: CheckedEdge) -> None:
        diag = edge.diagnostic
        values = {
            field: _metadata(edge.task, field)
            for field in METADATA_FIELDS
            if field in edge.metadata_fields
        }
        if not values or any(value is None for value in values.values()):
            return
        complete = set(values) == set(METADATA_FIELDS)
        if complete and all(value == 0 for value in values.values()):
            self._sample(RELEASE, diagnostic=diag, metadata_probe="all_zero")
            return
        maxima = {
            "dirty": 1,
            "state": 3,
            "clients": 1,
            "alias": 3,
            "prefetch": 1,
            "prefetch_src": 15,
            "accessed": 1,
            "tag_err": 1,
            "data_err": 1,
            "cdp_pf_depth": 3,
        }
        if complete and all(values[field] == maxima[field] for field in values):
            self._sample(RELEASE, diagnostic=diag, metadata_probe="all_ones")
            return
        probes: list[str] = []
        for field, value in values.items():
            if value == 0:
                continue
            if field in ("state", "alias"):
                probes.append(f"{field}_high" if value == 3 else f"{field}_low")
            elif field == "prefetch_src":
                probes.append("prefetch_src_high" if value >= 8 else "prefetch_src_low")
            elif field == "cdp_pf_depth":
                probes.append("cdp_depth_high" if value == 3 else "cdp_depth_low")
            else:
                probes.append(field)
        for probe in probes:
            self._sample(RELEASE, diagnostic=diag, metadata_probe=probe)

    def _sample_map(self, edge: CheckedEdge) -> None:
        diag = edge.diagnostic
        if edge.pending and edge.delivered is None:
            if "C-HANDOFF" not in edge.checks:
                return
            wait = None
            if edge.target_valid and not edge.target_ready and not edge.block_mask:
                wait = "target_wait"
            elif edge.block_mask and not edge.target_valid:
                wait = "blocked_wait"
            if wait is not None:
                if "C-BLOCK" not in edge.checks:
                    raise ValueError("head-preservation wait requires a checked blocker gate")
                self._map_waits.setdefault(edge.pending[0], set()).add(wait)
            return
        if "C-FIELDS" not in edge.checks and "C-ADDRESS" not in edge.checks:
            return
        if edge.delivered is None or edge.task is None or edge.head is None:
            return
        preserved_waits = self._map_waits.pop(edge.delivered, set())
        for field in edge.checked_fields & set(SAVED_FIELDS):
            self._sample(MAP, diagnostic=diag, saved_field=field)
        for field in edge.checked_fields & set(DERIVED_FIELDS):
            self._sample(MAP, diagnostic=diag, derived_field=field)
        for field in edge.checked_fields & set(IDENTITY_FIELDS):
            self._sample(MAP, diagnostic=diag, identity_field=field)
        if "C-FIELDS" in edge.checks:
            for wait in sorted(preserved_waits):
                self._sample(MAP, diagnostic=diag, head_preservation=wait)

        if "opcode" in edge.checked_fields and "opcode" in edge.head:
            opcode = edge.head["opcode"]
            if opcode in (0, 7, 8, 9, 31):
                self._sample(MAP, diagnostic=diag, opcode_probe=opcode)
        if "address" in edge.checked_fields and "address" in edge.head:
            self._sample(
                MAP,
                diagnostic=diag,
                address_region=_address_region(int(edge.head["address"])),
            )
        ret_to_src = _field(edge.task, "ret_to_src") if "ret_to_src" in edge.checked_fields else None
        trace_tag = _field(edge.task, "trace_tag") if "trace_tag" in edge.checked_fields else None
        if ret_to_src is not None:
            self._sample(MAP, diagnostic=diag, ret_to_src=ret_to_src)
        if trace_tag is not None:
            self._sample(MAP, diagnostic=diag, trace_tag=trace_tag)
        if ret_to_src is not None and trace_tag is not None:
            self._sample(
                MAP,
                diagnostic=diag,
                ret_to_src=ret_to_src,
                trace_tag=trace_tag,
            )

    def sample_pair(self, first: CheckedEdge, second: CheckedEdge) -> None:
        """Sample a compared pair of actual deliveries.

        The checker must have compared both visible task snapshots and the
        changed input field.  This method never derives expected output.
        """
        for edge in (first, second):
            self._validate_edge(edge)
            if edge.reset or edge.delivered is None or edge.head is None or edge.task is None:
                raise ValueError("paired coverage requires two checked task deliveries")
        if first.delivered == second.delivered or first.cycle == second.cycle:
            raise ValueError("paired coverage needs two distinct delivered identities")
        if first.cycle >= second.cycle:
            raise ValueError("paired coverage requires increasing delivery cycles")
        if first.head.keys() != second.head.keys():
            raise ValueError("paired coverage requires corresponding sampled input fields")
        diag = first.diagnostic or second.diagnostic
        checks = first.checks & second.checks
        before, after = first.head, second.head
        changed = {name for name in before if before[name] != after[name]}

        if (
            "C-FIELDS" in checks
            and len(changed) == 1
            and next(iter(changed)) in OMITTED_ATTRIBUTES
            and _visible_task_fields(first.task) == _visible_task_fields(second.task)
        ):
            self._sample(
                MAP,
                diagnostic=diag,
                omitted_attribute_local=next(iter(changed)),
            )

        if (
            "C-ADDRESS" in checks
            and changed == {"address"}
            and ((int(before["address"]) ^ int(after["address"])) & ~0b11_000) == 0
            and int(before["address"]) != int(after["address"])
            and _visible_task_fields(first.task) == _visible_task_fields(second.task)
        ):
            self._sample(
                MAP,
                diagnostic=diag,
                addr_4_3_local_invariance="visible_fields_unchanged",
            )

        if "C-QUEUE" in checks and len(changed) > 1:
            shared = [
                field
                for field in IDENTITY_FIELDS
                if field in before and field in after and before[field] == after[field]
            ]
            distinct = [
                field
                for field in IDENTITY_FIELDS
                if field in before and field in after and before[field] != after[field]
            ]
            if len(shared) == 1 and distinct:
                self._sample(
                    QUEUE,
                    diagnostic=diag,
                    order="partial_identity_preserved",
                )

    def sample_multi_hit(self, edge: CheckedEdge) -> None:
        """Sample an isolated multi-hit structural diagnostic, never formal."""
        if not edge.diagnostic:
            raise ValueError("multi-hit sampling is diagnostic-only")
        self._validate_edge(edge)
        if edge.delivered is None or edge.task is None or len(edge.hit_slots) < 2:
            raise ValueError("multi-hit diagnostic requires a real task delivery")
        cardinality = len(edge.hit_slots)
        if cardinality not in (2, 3):
            raise ValueError("multi-hit diagnostic supports two or three matching slots")
        self._sample(
            MULTI_HIT_DIAGNOSTIC,
            diagnostic=True,
            cardinality=cardinality,
            delivery="diagnostic_delivered",
        )
        structural = edge.diagnostic_checks
        if "lowest_index" in structural:
            if _field(edge.task, "slot") != min(edge.hit_slots):
                raise ValueError("multi-hit lowest-index comparison disagrees with checked slots")
            self._sample(MULTI_HIT_DIAGNOSTIC, diagnostic=True, lowest_index=0)
        if "metadata_or" in structural:
            self._sample(MULTI_HIT_DIAGNOSTIC, diagnostic=True, metadata_or=1)
        if "direction_or" in structural:
            self._sample(MULTI_HIT_DIAGNOSTIC, diagnostic=True, direction_or=1)
        if "error_or" in structural:
            self._sample(MULTI_HIT_DIAGNOSTIC, diagnostic=True, error_or=1)
        if {"lowest_index", "metadata_or", "direction_or", "error_or"} <= structural:
            self._sample(
                MULTI_HIT_DIAGNOSTIC,
                diagnostic=True,
                cardinality=cardinality,
                lowest_index=0,
                metadata_or=1,
                direction_or=1,
                error_or=1,
            )

    def sample_reset(self, pulse: CheckedReset) -> None:
        """Sample a settled reset window and checked local cancellation."""
        values = pulse.phase_values()
        diag = pulse.diagnostic
        self._sample(RESET, diagnostic=diag, **values)
        self._sample(RESET, diagnostic=diag, outcome="reset_hold_no_business_event")
        self._sample(RESET, diagnostic=diag, outcome="empty_observed")
        self._sample(RESET, diagnostic=diag, ram_external="empty_no_task")
        if pulse.cancelled:
            self._sample(RESET, diagnostic=diag, outcome="pending_cancelled")
        if pulse.old_identity_replayed:
            raise ValueError("old identity replay contradicts reset cancellation")

    def sample_reset_recovery(
        self,
        pulse: CheckedReset,
        terminal: Terminal,
        new_accept: CheckedEdge,
        first_opportunity: CheckedEdge | None = None,
        next_opportunity: CheckedEdge | None = None,
        *,
        seeded_repl: int | None = None,
    ) -> None:
        """Sample a closed reset recovery and its checked history phase."""
        terminal.validate()
        self._validate_edge(new_accept)
        if pulse.diagnostic or terminal.diagnostic or new_accept.diagnostic:
            raise ValueError("reset recovery must remain in the formal domain")
        uid = new_accept.accepted
        if (
            new_accept.reset
            or new_accept.pending
            or uid is None
            or uid not in terminal.delivered
            or not set(pulse.cancelled) <= set(terminal.cancelled)
        ):
            raise ValueError(
                "reset recovery requires the first new identity and all old cancellations"
            )
        self._sample(RESET, outcome="new_identity_delivered")
        self._sample(RESET, outcome="old_identity_not_replayed")
        self._sample(RESET, outcome="quiet_window")
        self._sample(RESET, ram_external="new_identity_readback")
        if first_opportunity is None:
            return

        edge = first_opportunity
        self._validate_edge(edge)
        if (
            edge.reset
            or edge.cycle != new_accept.cycle + 1
            or edge.pending[:1] != (uid,)
            or "C-RESET" not in edge.checks
        ):
            raise ValueError(
                "reset-history coverage requires the first checked post-accept opportunity"
            )
        previous = edge.previous_repl
        current = edge.current_repl
        if previous not in (0, 1) or current not in (0, 1):
            raise ValueError("reset-history coverage requires checked history bits")
        if seeded_repl is not None and seeded_repl != previous:
            raise ValueError("seeded history disagrees with the checker-owned previous sample")
        self._sample(
            RESET,
            history_previous=previous,
            history_current=current,
            history_effect="first_edge_old_history",
        )
        if previous == 0 and edge.block_mask & 2 and edge.target_ready and not edge.target_valid:
            self._sample(RESET, history_effect="replacement_wait")
        elif previous == 1 and edge.delivered == uid and edge.hit_slots == (edge.slot.index if edge.slot else -1,):
            self._sample(RESET, history_effect="nested_delivery")

        if next_opportunity is not None:
            follow = next_opportunity
            self._validate_edge(follow)
            if (
                follow.reset
                or follow.cycle != edge.cycle + 1
                or follow.previous_repl not in (0, 1)
                or follow.current_repl not in (0, 1)
                or "C-RESET" not in follow.checks
            ):
                raise ValueError("next reset-history opportunity requires consecutive checked edges")
            if follow.previous_repl == current:
                self._sample(
                    RESET,
                    history_previous=follow.previous_repl,
                    history_current=follow.current_repl,
                    history_effect="next_edge_new_history",
                )

    def sample_terminal(self, terminal: Terminal) -> None:
        """Sample completion only after the checker has closed the quiet window."""
        terminal.validate()
        diag = terminal.diagnostic
        if terminal.old_identity_replayed:
            raise ValueError("old identity replay contradicts terminal completion")
        if terminal.delivered:
            self._sample(QUEUE, diagnostic=diag, terminal="drained")
            self._sample(QUEUE, diagnostic=diag, terminal="quiet")
        if len(terminal.delivered) >= 4 and not terminal.cancelled:
            self._sample(QUEUE, diagnostic=diag, order="ordered_wrap_and_drain")
