"""Functional coverage model for the real reri_error_adapter DUT.

The definitions trace every design checkpoint to a Toffee cover group.  Formal
groups are sampled only from observations made after a real DUT comparison.
Deferred or unobservable contract areas remain as normal bins so they show up
as real gaps instead of being deleted or made optional.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# Address classes used by the TL decoder observations.
ADDR_HEAD = 0
ADDR_CONTROL = 1
ADDR_STATUS = 2
ADDR_ADDRESS = 3
ADDR_RESERVED_18 = 4
ADDR_RESERVED_20 = 5
ADDR_TIMESTAMP = 6
ADDR_RESERVED_HEAD_WINDOW = 7
ADDR_RESERVED_SLOT_TAIL = 8
ADDR_WINDOW_OUTSIDE = 9
ADDR_UNMAPPED = 10

# Error severity and event classes.
SEVERITY_NONE = 0
SEVERITY_CE = 1
SEVERITY_UED = 2
SEVERITY_UEC = 3

ERR_ROUTE_CROSS_INCLUDE = (
    ("source_0", "value_1", "slot_0"),
    ("source_0", "value_0", "slot_1"),
    ("source_1", "value_1", "slot_2"),
    ("source_1", "value_0", "slot_3"),
    ("source_2", "not_present", "slot_4"),
    ("source_3", "value_0", "slot_6"),
    ("source_3", "value_1", "slot_7"),
)

CSR_MAP_CROSS_INCLUDE = tuple(
    (f"slot_{slot}", offset, access)
    for slot in range(8)
    for offset in (
        "control",
        "status",
        "address",
        "reserved_18",
        "reserved_20",
        "timestamp",
    )
    for access in ("record_read", "record_write")
)

NOTIFY_CROSS_INCLUDE = (
    ("none", "none"),
    ("ce", "single"),
    ("ce", "multi"),
    ("ued", "single"),
    ("ued", "multi"),
    ("uec", "single"),
    ("uec", "multi"),
    ("mixed", "single"),
    ("mixed", "multi"),
)


TL_CHANNEL_COVERAGE = CoverGroupDef(
    "G-TL-INTERFACE.channel",
    (
        CoverPointDef(
            "handshake",
            {
                "idle_00": Bin.values(0),
                "ready_only_01": Bin.values(1),
                "wait_10": Bin.values(2),
                "accepted_11": Bin.values(3),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "request_kind",
            {
                "read": Bin.values(0),
                "write": Bin.values(1),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "d_valid",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "response_opcode",
            {
                "write_0": Bin.values(0),
                "read_1": Bin.values(1),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "size",
            {
                "size_0": Bin.values(0),
                "size_1": Bin.values(1),
                "size_2": Bin.values(2),
                "size_3": Bin.values(3),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "source_class",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "mid": Bin.values(2),
                "max": Bin.values(3),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
        CoverPointDef(
            "response_pair",
            {
                "no_response": Bin.values(0),
                "one_response": Bin.values(1),
            },
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
    ),
    crosses=(
        CrossDef(
            "handshake_x_request_kind",
            ("handshake", "request_kind"),
            description="C-TL-CHANNEL R-TL-CHANNEL S-TL-HANDSHAKE",
        ),
    ),
)


TL_DECODE_COVERAGE = CoverGroupDef(
    "G-TL-INTERFACE.decode",
    (
        CoverPointDef(
            "address_class",
            {
                "head": Bin.values(ADDR_HEAD),
                "control": Bin.values(ADDR_CONTROL),
                "status": Bin.values(ADDR_STATUS),
                "address": Bin.values(ADDR_ADDRESS),
                "reserved_18": Bin.values(ADDR_RESERVED_18),
                "reserved_20": Bin.values(ADDR_RESERVED_20),
                "timestamp": Bin.values(ADDR_TIMESTAMP),
                "reserved_head_window": Bin.values(ADDR_RESERVED_HEAD_WINDOW),
                "reserved_slot_tail": Bin.values(ADDR_RESERVED_SLOT_TAIL),
                "window_outside": Bin.values(ADDR_WINDOW_OUTSIDE),
                "unmapped": Bin.values(ADDR_UNMAPPED),
            },
            description="C-TL-DECODE R-TL-DECODE S-TL-READ-MAP S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "window_select",
            {
                "window_0": Bin.values(0),
                "window_1": Bin.values(1),
                "window_2": Bin.values(2),
                "window_3": Bin.values(3),
            },
            description="C-TL-DECODE R-TL-DECODE S-TL-READ-MAP S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "record_slot",
            {
                "slot_0": Bin.values(0),
                "slot_1": Bin.values(1),
                "slot_2": Bin.values(2),
                "slot_3": Bin.values(3),
                "slot_4": Bin.values(4),
                "slot_5": Bin.values(5),
                "slot_6": Bin.values(6),
                "slot_7": Bin.values(7),
                "not_record": Bin.values(8),
            },
            description="C-TL-DECODE R-TL-DECODE S-TL-READ-MAP S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "opcode_class",
            {
                "read_4": Bin.values(0),
                "write_0": Bin.values(1),
            },
            description="C-TL-DECODE R-TL-DECODE S-TL-READ-MAP",
        ),
    ),
)


TL_WRITE_COVERAGE = CoverGroupDef(
    "G-TL-INTERFACE.write",
    (
        CoverPointDef(
            "mask",
            {
                "mask_00": Bin.values(0x00),
                "mask_01": Bin.values(0x01),
                "mask_02": Bin.values(0x02),
                "mask_04": Bin.values(0x04),
                "mask_08": Bin.values(0x08),
                "mask_10": Bin.values(0x10),
                "mask_20": Bin.values(0x20),
                "mask_40": Bin.values(0x40),
                "mask_80": Bin.values(0x80),
                "mask_55": Bin.values(0x55),
                "mask_aa": Bin.values(0xAA),
                "mask_ff": Bin.values(0xFF),
            },
            description="C-TL-WRITE R-TL-WRITE S-TL-WRITE-MASK S-TL-WRITE-NOACCEPT",
        ),
        CoverPointDef(
            "write_target",
            {
                "control": Bin.values(0),
                "status": Bin.values(1),
                "address": Bin.values(2),
                "timestamp": Bin.values(3),
                "reserved": Bin.values(4),
                "unmapped": Bin.values(5),
            },
            description="C-TL-WRITE R-TL-WRITE S-TL-WRITE-MASK S-TL-WRITE-NOACCEPT",
        ),
        CoverPointDef(
            "acceptance",
            {
                "not_accepted": Bin.values(0),
                "accepted": Bin.values(1),
            },
            description="C-TL-WRITE R-TL-WRITE S-TL-WRITE-MASK S-TL-WRITE-NOACCEPT",
        ),
        CoverPointDef(
            "byte_effect",
            {
                "zero_mask_no_change": Bin.values(0),
                "selected_bytes_changed": Bin.values(1),
                "unselected_bytes_preserved": Bin.values(2),
            },
            description="C-TL-WRITE R-TL-WRITE S-TL-WRITE-MASK",
        ),
    ),
)


ERR_ENABLE_COVERAGE = CoverGroupDef(
    "G-ERR-EVENT.enable",
    (
        CoverPointDef(
            "source",
            {
                "source_0": Bin.values(0),
                "source_1": Bin.values(1),
                "source_2": Bin.values(2),
                "source_3": Bin.values(3),
            },
            description="C-ERR-ENABLE R-ERR-ENABLE S-ERR-FILTER",
        ),
        CoverPointDef(
            "severity",
            {
                "severity_0": Bin.values(0),
                "severity_1": Bin.values(1),
                "severity_2": Bin.values(2),
                "severity_3": Bin.values(3),
            },
            description="C-ERR-ENABLE R-ERR-ENABLE S-ERR-FILTER",
        ),
        CoverPointDef(
            "enable",
            {
                "disabled": Bin.values(0),
                "enabled": Bin.values(1),
            },
            description="C-ERR-ENABLE R-ERR-ENABLE S-ERR-FILTER",
        ),
        CoverPointDef(
            "outcome",
            {
                "recorded": Bin.values(0),
                "filtered_severity_zero": Bin.values(1),
                "filtered_disabled": Bin.values(2),
                "no_valid": Bin.values(3),
            },
            description="C-ERR-ENABLE R-ERR-ENABLE S-ERR-FILTER",
        ),
    ),
    crosses=(
        CrossDef(
            "source_x_severity_x_enable",
            ("source", "severity", "enable"),
            description="C-ERR-ENABLE R-ERR-ENABLE S-ERR-FILTER",
        ),
    ),
)


ERR_ROUTE_COVERAGE = CoverGroupDef(
    "G-ERR-EVENT.route",
    (
        CoverPointDef(
            "source",
            {
                "source_0": Bin.values(0),
                "source_1": Bin.values(1),
                "source_2": Bin.values(2),
                "source_3": Bin.values(3),
            },
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE",
        ),
        CoverPointDef(
            "error_source",
            {
                "value_0": Bin.values(0),
                "value_1": Bin.values(1),
                "not_present": Bin.values(2),
            },
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE",
        ),
        CoverPointDef(
            "routed_slot",
            {
                "slot_0": Bin.values(0),
                "slot_1": Bin.values(1),
                "slot_2": Bin.values(2),
                "slot_3": Bin.values(3),
                "slot_4": Bin.values(4),
                "slot_5": Bin.values(5),
                "slot_6": Bin.values(6),
                "slot_7": Bin.values(7),
            },
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE OPEN-04 slot_5_must_remain_visible",
        ),
        CoverPointDef(
            "severity",
            {
                "ce": Bin.values(1),
                "ued": Bin.values(2),
                "uec": Bin.values(3),
            },
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE",
        ),
        CoverPointDef(
            "non_target_clean",
            {
                "changed": Bin.values(0),
                "clean": Bin.values(1),
            },
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE",
        ),
    ),
    crosses=(
        CrossDef(
            "source_x_error_source_x_slot",
            ("source", "error_source", "routed_slot"),
            include=ERR_ROUTE_CROSS_INCLUDE,
            description="C-ERR-ROUTE R-ERR-ROUTE S-ERR-ROUTE-SINGLE OPEN-04",
        ),
    ),
)


ERR_PRIORITY_COVERAGE = CoverGroupDef(
    "G-ERR-EVENT.priority",
    (
        CoverPointDef(
            "previous_class",
            {
                "empty": Bin.values(0),
                "ce": Bin.values(1),
                "ued": Bin.values(2),
                "uec": Bin.values(3),
            },
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
        CoverPointDef(
            "new_severity",
            {
                "ce": Bin.values(1),
                "ued": Bin.values(2),
                "uec": Bin.values(3),
            },
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
        CoverPointDef(
            "transition",
            {
                "first_record": Bin.values(0),
                "same_severity": Bin.values(1),
                "upgrade": Bin.values(2),
                "downgrade": Bin.values(3),
            },
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
        CoverPointDef(
            "address_overwrite",
            {
                "preserved": Bin.values(0),
                "replaced": Bin.values(1),
            },
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
        CoverPointDef(
            "mo_observed",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
    ),
    crosses=(
        CrossDef(
            "previous_class_x_new_severity",
            ("previous_class", "new_severity"),
            description="C-ERR-PRIORITY R-ERR-PRIORITY S-ERR-SEVERITY",
        ),
    ),
)


ERR_COUNT_COVERAGE = CoverGroupDef(
    "G-ERR-EVENT.count",
    (
        CoverPointDef(
            "event_class",
            {
                "ce": Bin.values(0),
                "ued": Bin.values(1),
                "uec": Bin.values(2),
            },
            description="C-ERR-COUNT R-ERR-COUNT S-ERR-CE-COUNT",
        ),
        CoverPointDef(
            "count_enable",
            {
                "disabled": Bin.values(0),
                "enabled": Bin.values(1),
            },
            description="C-ERR-COUNT R-ERR-COUNT S-ERR-CE-COUNT",
        ),
        CoverPointDef(
            "count_bucket",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "small": Bin.values(2),
                "pre_saturation": Bin.values(3),
                "saturation": Bin.values(4),
                "post_saturation": Bin.values(5),
            },
            description="C-ERR-COUNT R-ERR-COUNT S-ERR-CE-COUNT",
        ),
        CoverPointDef(
            "overflow",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description="C-ERR-COUNT R-ERR-COUNT S-ERR-CE-COUNT",
        ),
        CoverPointDef(
            "incremented",
            {
                "no": Bin.values(0),
                "yes": Bin.values(1),
            },
            description="C-ERR-COUNT R-ERR-COUNT S-ERR-CE-COUNT",
        ),
    ),
)


CSR_MAP_COVERAGE = CoverGroupDef(
    "G-RECORD-CSR.map",
    (
        CoverPointDef(
            "access_kind",
            {
                "head_read": Bin.values(0),
                "head_write": Bin.values(1),
                "record_read": Bin.values(2),
                "record_write": Bin.values(3),
                "reserved_read": Bin.values(4),
                "reserved_write": Bin.values(5),
                "unmapped_read": Bin.values(6),
                "unmapped_write": Bin.values(7),
            },
            description="C-CSR-MAP R-CSR-MAP S-CSR-READ-MAP S-CSR-WRITE-MAP",
        ),
        CoverPointDef(
            "record_slot",
            {
                "slot_0": Bin.values(0),
                "slot_1": Bin.values(1),
                "slot_2": Bin.values(2),
                "slot_3": Bin.values(3),
                "slot_4": Bin.values(4),
                "slot_5": Bin.values(5),
                "slot_6": Bin.values(6),
                "slot_7": Bin.values(7),
                "not_record": Bin.values(8),
            },
            description="C-CSR-MAP R-CSR-MAP S-CSR-READ-MAP S-CSR-WRITE-MAP",
        ),
        CoverPointDef(
            "offset",
            {
                "control": Bin.values(0),
                "status": Bin.values(1),
                "address": Bin.values(2),
                "reserved_18": Bin.values(3),
                "reserved_20": Bin.values(4),
                "timestamp": Bin.values(5),
                "head_or_unmapped": Bin.values(6),
            },
            description="C-CSR-MAP R-CSR-MAP S-CSR-READ-MAP S-CSR-WRITE-MAP",
        ),
        CoverPointDef(
            "non_target_clean",
            {
                "changed": Bin.values(0),
                "clean": Bin.values(1),
            },
            description="C-CSR-MAP R-CSR-MAP S-CSR-READ-MAP S-CSR-WRITE-MAP",
        ),
    ),
    crosses=(
        CrossDef(
            "slot_x_offset_x_access",
            ("record_slot", "offset", "access_kind"),
            include=CSR_MAP_CROSS_INCLUDE,
            description="C-CSR-MAP R-CSR-MAP S-CSR-READ-MAP S-CSR-WRITE-MAP",
        ),
    ),
)


CSR_FIELDS_COVERAGE = CoverGroupDef(
    "G-RECORD-CSR.fields",
    (
        CoverPointDef(
            "field",
            {
                "control": Bin.values(0),
                "status": Bin.values(1),
                "address": Bin.values(2),
                "timestamp": Bin.values(3),
            },
            description="C-CSR-FIELDS R-CSR-FIELDS S-CSR-CONTROL S-CSR-STATUS S-CSR-ADDR-TIME",
        ),
        CoverPointDef(
            "pattern",
            {
                "zero": Bin.values(0),
                "all_ones": Bin.values(1),
                "walking_one": Bin.values(2),
                "reserved_pattern": Bin.values(3),
                "other": Bin.values(4),
            },
            description="C-CSR-FIELDS R-CSR-FIELDS S-CSR-CONTROL S-CSR-STATUS S-CSR-ADDR-TIME",
        ),
        CoverPointDef(
            "occupancy",
            {
                "v0": Bin.values(0),
                "v1": Bin.values(1),
            },
            description="C-CSR-FIELDS R-CSR-FIELDS S-CSR-CONTROL S-CSR-STATUS S-CSR-ADDR-TIME",
        ),
        CoverPointDef(
            "write_outcome",
            {
                "accepted": Bin.values(0),
                "ignored_due_v1": Bin.values(1),
            },
            description="C-CSR-FIELDS R-CSR-FIELDS S-CSR-CONTROL S-CSR-STATUS S-CSR-ADDR-TIME",
        ),
    ),
    crosses=(
        CrossDef(
            "field_x_pattern_x_occupancy",
            ("field", "pattern", "occupancy"),
            description="C-CSR-FIELDS R-CSR-FIELDS S-CSR-CONTROL S-CSR-STATUS S-CSR-ADDR-TIME",
        ),
    ),
)


CSR_INJECT_COVERAGE = CoverGroupDef(
    "G-RECORD-CSR.inject",
    (
        CoverPointDef(
            "eid_value",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "max_ffff": Bin.values(3),
                "other": Bin.values(4),
            },
            description="C-CSR-INJECT R-CSR-INJECT S-CSR-EID",
        ),
        CoverPointDef(
            "phase",
            {
                "loaded": Bin.values(0),
                "decrementing": Bin.values(1),
                "complete_candidate": Bin.values(2),
                "occupied_blocked": Bin.values(3),
                "cleared": Bin.values(4),
            },
            description="C-CSR-INJECT R-CSR-INJECT S-CSR-EID",
        ),
        CoverPointDef(
            "occupancy",
            {
                "v0": Bin.values(0),
                "v1": Bin.values(1),
            },
            description="C-CSR-INJECT R-CSR-INJECT S-CSR-EID",
        ),
        CoverPointDef(
            "eid_write",
            {
                "not_written": Bin.values(0),
                "written": Bin.values(1),
            },
            description="C-CSR-INJECT R-CSR-INJECT S-CSR-EID",
        ),
    ),
)


NOTIFY_COVERAGE = CoverGroupDef(
    "G-NOTIFY.output",
    (
        CoverPointDef(
            "notify_class",
            {
                "none": Bin.values(0),
                "ce": Bin.values(1),
                "ued": Bin.values(2),
                "uec": Bin.values(3),
                "mixed": Bin.values(4),
            },
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
        CoverPointDef(
            "nmi",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
        CoverPointDef(
            "extern_irq",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
        CoverPointDef(
            "scope",
            {
                "none": Bin.values(0),
                "single": Bin.values(1),
                "multi": Bin.values(2),
            },
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
        CoverPointDef(
            "history",
            {
                "aggregate": Bin.values(0),
                "hold": Bin.values(1),
                "control_change": Bin.values(2),
                "clear": Bin.values(3),
                "reset": Bin.values(4),
            },
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
    ),
    crosses=(
        CrossDef(
            "class_x_scope",
            ("notify_class", "scope"),
            include=NOTIFY_CROSS_INCLUDE,
            description="C-IRQ-OUTPUT R-IRQ-OUTPUT S-IRQ-AGGREGATE S-IRQ-CLEAR",
        ),
    ),
)


RESET_STATE_COVERAGE = CoverGroupDef(
    "G-RESET.state",
    (
        CoverPointDef(
            "phase",
            {
                "pre_reset": Bin.values(0),
                "async_asserted": Bin.values(1),
                "clock_held": Bin.values(2),
                "released": Bin.values(3),
            },
            description="C-RESET-STATE R-RESET-STATE S-RESET-STATE",
        ),
        CoverPointDef(
            "observed_condition",
            {
                "dirty_before_reset": Bin.values(0),
                "clean_after_assert": Bin.values(1),
                "control_else_one": Bin.values(2),
                "irq_cleared": Bin.values(3),
                "first_access_after_release": Bin.values(4),
            },
            description="C-RESET-STATE R-RESET-STATE S-RESET-STATE",
        ),
    ),
)


RESET_CANCEL_COVERAGE = CoverGroupDef(
    "G-RESET.cancel",
    (
        CoverPointDef(
            "precondition",
            {
                "idle": Bin.values(0),
                "backpressure": Bin.values(1),
                "accepted_write": Bin.values(2),
                "valid_event": Bin.values(3),
                "valid_record": Bin.values(4),
            },
            description="C-RESET-CANCEL R-RESET-CANCEL S-RESET-CANCEL OPEN-07",
        ),
        CoverPointDef(
            "cancel_effect",
            {
                "request_cancelled": Bin.values(0),
                "event_cancelled": Bin.values(1),
                "state_cleared": Bin.values(2),
                "first_access_recovered": Bin.values(3),
            },
            description="C-RESET-CANCEL R-RESET-CANCEL S-RESET-CANCEL OPEN-07",
        ),
    ),
)


ADDR_CANONICAL_COVERAGE = CoverGroupDef(
    "G-ACCESS-BOUNDARY.canonical",
    (
        CoverPointDef(
            "window_select",
            {
                "window_0": Bin.values(0),
                "window_1": Bin.values(1),
                "window_2": Bin.values(2),
                "window_3": Bin.values(3),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "canonical_class",
            {
                "head": Bin.values(0),
                "record": Bin.values(1),
                "reserved": Bin.values(2),
                "outside": Bin.values(3),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "alignment",
            {
                "aligned": Bin.values(0),
                "unaligned": Bin.values(1),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "high_address",
            {
                "zero_high": Bin.values(0),
                "nonzero_high": Bin.values(1),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-CANONICAL",
        ),
        CoverPointDef(
            "side_effect_clean",
            {
                "changed": Bin.values(0),
                "clean": Bin.values(1),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-CANONICAL",
        ),
    ),
)


ADDR_ALIAS_COVERAGE = CoverGroupDef(
    "G-ACCESS-BOUNDARY.alias",
    (
        CoverPointDef(
            "alias_kind",
            {
                "high_bits_changed": Bin.values(0),
                "low_bits_changed": Bin.values(1),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-ALIAS OPEN-05",
        ),
        CoverPointDef(
            "observed_match",
            {
                "no_alias": Bin.values(0),
                "aliases_target": Bin.values(1),
            },
            description="C-ADDR-ALIAS R-ADDR-ALIAS S-ADDR-ALIAS OPEN-05",
        ),
    ),
)


RESERVED_ACCESS_COVERAGE = CoverGroupDef(
    "G-ACCESS-BOUNDARY.reserved",
    (
        CoverPointDef(
            "access_kind",
            {
                "reserved_18_38": Bin.values(0),
                "reserved_58_60": Bin.values(1),
                "outside_window": Bin.values(2),
                "illegal_opcode": Bin.values(3),
                "mask_zero_read": Bin.values(4),
            },
            description="C-RESERVED-ACCESS R-RESERVED-ACCESS S-RESERVED-ACCESS OPEN-01 OPEN-05",
        ),
        CoverPointDef(
            "response_class",
            {
                "error_response": Bin.values(1),
                "zero_no_error": Bin.values(0),
            },
            description="C-RESERVED-ACCESS R-RESERVED-ACCESS S-RESERVED-ACCESS OPEN-01 OPEN-05",
        ),
        CoverPointDef(
            "write_side_effect",
            {
                "none": Bin.values(0),
                "modified": Bin.values(1),
            },
            description="C-RESERVED-ACCESS R-RESERVED-ACCESS S-RESERVED-ACCESS OPEN-01 OPEN-05",
        ),
    ),
)


SELFTEST_COVERAGE = CoverGroupDef(
    "reri_error_adapter.selftest",
    (
        CoverPointDef(
            "real_snapshot_sampled",
            {
                "not_sampled": Bin.values(0),
                "sampled": Bin.values(1),
            },
            description="SELFTEST auxiliary group; never formal DUT functional coverage",
        ),
    ),
)


FORMAL_COVERAGE_GROUPS = (
    TL_CHANNEL_COVERAGE,
    TL_DECODE_COVERAGE,
    TL_WRITE_COVERAGE,
    ERR_ENABLE_COVERAGE,
    ERR_ROUTE_COVERAGE,
    ERR_PRIORITY_COVERAGE,
    ERR_COUNT_COVERAGE,
    CSR_MAP_COVERAGE,
    CSR_FIELDS_COVERAGE,
    CSR_INJECT_COVERAGE,
    NOTIFY_COVERAGE,
    RESET_STATE_COVERAGE,
    RESET_CANCEL_COVERAGE,
    ADDR_CANONICAL_COVERAGE,
    ADDR_ALIAS_COVERAGE,
    RESERVED_ACCESS_COVERAGE,
)


COVERAGE_TRACEABILITY: dict[str, dict[str, Any]] = {
    "G-TL-INTERFACE.channel": {
        "behavior_group": "G-TL-INTERFACE",
        "requirements": ("R-TL-CHANNEL",),
        "checkpoint": "C-TL-CHANNEL",
        "scenarios": ("S-TL-HANDSHAKE", "S-TL-BACKPRESSURE"),
        "observation": "A/D handshake, mirrored identity, and paired response sampled per clock edge",
    },
    "G-TL-INTERFACE.decode": {
        "behavior_group": "G-TL-INTERFACE",
        "requirements": ("R-TL-DECODE",),
        "checkpoint": "C-TL-DECODE",
        "scenarios": ("S-TL-READ-MAP", "S-ADDR-CANONICAL"),
        "observation": "Decoded address window, record slot, CSR offset, and opcode from accepted TL requests",
    },
    "G-TL-INTERFACE.write": {
        "behavior_group": "G-TL-INTERFACE",
        "requirements": ("R-TL-WRITE",),
        "checkpoint": "C-TL-WRITE",
        "scenarios": ("S-TL-WRITE-MASK", "S-TL-WRITE-NOACCEPT"),
        "observation": "Accepted write mask, target, and byte-merge effects checked before and after the edge",
    },
    "G-ERR-EVENT.enable": {
        "behavior_group": "G-ERR-EVENT",
        "requirements": ("R-ERR-ENABLE",),
        "checkpoint": "C-ERR-ENABLE",
        "scenarios": ("S-ERR-FILTER",),
        "observation": "Per-source valid, severity, slot enable, and filtered/recorded outcome",
    },
    "G-ERR-EVENT.route": {
        "behavior_group": "G-ERR-EVENT",
        "requirements": ("R-ERR-ROUTE",),
        "checkpoint": "C-ERR-ROUTE",
        "scenarios": ("S-ERR-ROUTE-SINGLE",),
        "observation": (
            "Single-source routing into candidate slots with explicit "
            "observation of slot 5 as a visible gap"
        ),
    },
    "G-ERR-EVENT.priority": {
        "behavior_group": "G-ERR-EVENT",
        "requirements": ("R-ERR-PRIORITY",),
        "checkpoint": "C-ERR-PRIORITY",
        "scenarios": ("S-ERR-SEVERITY",),
        "observation": "Severity history, overwrite decision, and MO state after each real event",
    },
    "G-ERR-EVENT.count": {
        "behavior_group": "G-ERR-EVENT",
        "requirements": ("R-ERR-COUNT",),
        "checkpoint": "C-ERR-COUNT",
        "scenarios": ("S-ERR-CE-COUNT",),
        "observation": "CE count bucket, saturation, overflow, and increment decision after each event",
    },
    "G-RECORD-CSR.map": {
        "behavior_group": "G-RECORD-CSR",
        "requirements": ("R-CSR-MAP",),
        "checkpoint": "C-CSR-MAP",
        "scenarios": ("S-CSR-READ-MAP", "S-CSR-WRITE-MAP"),
        "observation": "Head, record, reserved, and unmapped CSR access kind plus non-target isolation",
    },
    "G-RECORD-CSR.fields": {
        "behavior_group": "G-RECORD-CSR",
        "requirements": ("R-CSR-FIELDS",),
        "checkpoint": "C-CSR-FIELDS",
        "scenarios": ("S-CSR-CONTROL", "S-CSR-STATUS", "S-CSR-ADDR-TIME"),
        "observation": "Field, write pattern, occupancy, and accepted/ignored write outcome",
    },
    "G-RECORD-CSR.inject": {
        "behavior_group": "G-RECORD-CSR",
        "requirements": ("R-CSR-INJECT",),
        "checkpoint": "C-CSR-INJECT",
        "scenarios": ("S-CSR-EID",),
        "observation": "EID value, injection phase, occupancy, and Control-write load",
    },
    "G-NOTIFY.output": {
        "behavior_group": "G-NOTIFY",
        "requirements": ("R-IRQ-OUTPUT",),
        "checkpoint": "C-IRQ-OUTPUT",
        "scenarios": ("S-IRQ-AGGREGATE", "S-IRQ-CLEAR"),
        "observation": "Both interrupt outputs, contributing classes, scope, and aggregate/hold/clear history",
    },
    "G-RESET.state": {
        "behavior_group": "G-RESET",
        "requirements": ("R-RESET-STATE",),
        "checkpoint": "C-RESET-STATE",
        "scenarios": ("S-RESET-STATE",),
        "observation": "Pre-reset, asynchronous assert, held clock, and release observations",
    },
    "G-RESET.cancel": {
        "behavior_group": "G-RESET",
        "requirements": ("R-RESET-CANCEL",),
        "checkpoint": "C-RESET-CANCEL",
        "scenarios": ("S-RESET-CANCEL",),
        "observation": "Deferred until the platform cancellation contract is available",
    },
    "G-ACCESS-BOUNDARY.canonical": {
        "behavior_group": "G-ACCESS-BOUNDARY",
        "requirements": ("R-ADDR-ALIAS",),
        "checkpoint": "C-ADDR-ALIAS",
        "scenarios": ("S-ADDR-CANONICAL",),
        "observation": "Canonical aligned access and window selection; non-canonical bins remain visible",
    },
    "G-ACCESS-BOUNDARY.alias": {
        "behavior_group": "G-ACCESS-BOUNDARY",
        "requirements": ("R-ADDR-ALIAS",),
        "checkpoint": "C-ADDR-ALIAS",
        "scenarios": ("S-ADDR-ALIAS",),
        "observation": "Deferred until the address-window and alias contract is available",
    },
    "G-ACCESS-BOUNDARY.reserved": {
        "behavior_group": "G-ACCESS-BOUNDARY",
        "requirements": ("R-RESERVED-ACCESS",),
        "checkpoint": "C-RESERVED-ACCESS",
        "scenarios": ("S-RESERVED-ACCESS",),
        "observation": (
            "Header/reserved payload offsets return zero and ignore writes; "
            "response_class remains a visible gap pending the bus contract"
        ),
    },
}


COVERAGE_POINT_NAMES: dict[str, tuple[str, ...]] = {
    "G-TL-INTERFACE.channel": (
        "handshake",
        "request_kind",
        "d_valid",
        "response_opcode",
        "size",
        "source_class",
        "response_pair",
    ),
    "G-TL-INTERFACE.decode": (
        "address_class",
        "window_select",
        "record_slot",
        "opcode_class",
    ),
    "G-TL-INTERFACE.write": (
        "mask",
        "write_target",
        "acceptance",
        "byte_effect",
    ),
    "G-ERR-EVENT.enable": ("source", "severity", "enable", "outcome"),
    "G-ERR-EVENT.route": (
        "source",
        "error_source",
        "routed_slot",
        "severity",
        "non_target_clean",
    ),
    "G-ERR-EVENT.priority": (
        "previous_class",
        "new_severity",
        "transition",
        "address_overwrite",
        "mo_observed",
    ),
    "G-ERR-EVENT.count": (
        "event_class",
        "count_enable",
        "count_bucket",
        "overflow",
        "incremented",
    ),
    "G-RECORD-CSR.map": (
        "access_kind",
        "record_slot",
        "offset",
        "non_target_clean",
    ),
    "G-RECORD-CSR.fields": (
        "field",
        "pattern",
        "occupancy",
        "write_outcome",
    ),
    "G-RECORD-CSR.inject": (
        "eid_value",
        "phase",
        "occupancy",
        "eid_write",
    ),
    "G-NOTIFY.output": (
        "notify_class",
        "nmi",
        "extern_irq",
        "scope",
        "history",
    ),
    "G-RESET.state": ("phase", "observed_condition"),
    "G-RESET.cancel": ("precondition", "cancel_effect"),
    "G-ACCESS-BOUNDARY.canonical": (
        "window_select",
        "canonical_class",
        "alignment",
        "high_address",
        "side_effect_clean",
    ),
    "G-ACCESS-BOUNDARY.alias": ("alias_kind", "observed_match"),
    "G-ACCESS-BOUNDARY.reserved": (
        "access_kind",
        "response_class",
        "write_side_effect",
    ),
}


COVERAGE_CROSS_NAMES: dict[str, tuple[str, ...]] = {
    "G-TL-INTERFACE.channel": ("handshake_x_request_kind",),
    "G-ERR-EVENT.enable": ("source_x_severity_x_enable",),
    "G-ERR-EVENT.route": ("source_x_error_source_x_slot",),
    "G-ERR-EVENT.priority": ("previous_class_x_new_severity",),
    "G-RECORD-CSR.map": ("slot_x_offset_x_access",),
    "G-RECORD-CSR.fields": ("field_x_pattern_x_occupancy",),
    "G-NOTIFY.output": ("class_x_scope",),
}


DEFERRED_COVERAGE_GAPS: dict[str, dict[str, str]] = {
    "S-TL-BACKPRESSURE.stability": {
        "status": "gap",
        "owner": "TL protocol/integration owner",
        "reason": "OPEN-01 does not define producer hold, response stability, or withdrawal behavior",
        "next_action": "Provide the versioned TL wrapper contract, then exercise held and withdrawn requests",
    },
    "S-ERR-PULSE-HOLD": {
        "status": "gap",
        "owner": "upstream error producer owner",
        "reason": "OPEN-02 does not define pulse, level, or retry lifetime for error valid",
        "next_action": "Provide the error producer contract, then distinguish pulse and held-valid histories",
    },
    "S-ERR-ROUTE-MULTI": {
        "status": "gap",
        "owner": "upstream error producer owner",
        "reason": "OPEN-02 does not define legal same-cycle multi-source events or collision priority",
        "next_action": "Provide the concurrent event legality and collision rules before driving combinations",
    },
    "S-ERR-SW-HW-RACE": {
        "status": "gap",
        "owner": "RERI/register owner",
        "reason": "OPEN-02/03/12 do not define software and hardware same-cycle priority",
        "next_action": "Provide the register and event conflict contract before constructing the race",
    },
    "S-CSR-EID-RACE": {
        "status": "gap",
        "owner": "RERI/register owner",
        "reason": "OPEN-03/12 do not define EID completion races with software writes or events",
        "next_action": "Provide the EID completion and priority contract",
    },
    "S-RESET-CANCEL": {
        "status": "gap",
        "owner": "SoC reset owner",
        "reason": "OPEN-07 does not define asynchronous reset behavior for in-flight requests or events",
        "next_action": "Provide the reset-domain and cancellation contract",
    },
    "S-ADDR-ALIAS": {
        "status": "gap",
        "owner": "system bus/integration owner",
        "reason": "OPEN-05 does not define address alignment or high/low-bit alias behavior",
        "next_action": "Provide the address-window and alias contract",
    },
    "S-OPEN-TL-REJECTION": {
        "status": "gap",
        "owner": "system bus/integration owner",
        "reason": "OPEN-01/05 do not define out-of-window, illegal-opcode, or mask-zero read rejection semantics",
        "next_action": "Provide the legal request domain and error/rejection contract before asserting responses",
    },
}


def _bin_kind_name(bin_def: Any) -> str:
    kind = getattr(bin_def, "kind", None)
    return str(getattr(kind, "value", kind))


def validate_coverage_model() -> None:
    """Check that every formal group is traceable to one checkpoint."""

    definition_names = {definition.name for definition in FORMAL_COVERAGE_GROUPS}
    if definition_names != set(COVERAGE_TRACEABILITY):
        missing = definition_names - set(COVERAGE_TRACEABILITY)
        extra = set(COVERAGE_TRACEABILITY) - definition_names
        raise ValueError(
            f"coverage traceability mismatch: missing={missing}, extra={extra}"
        )
    if definition_names != set(COVERAGE_POINT_NAMES):
        raise ValueError("coverage point-name map does not match formal groups")
    if set(COVERAGE_CROSS_NAMES) - definition_names:
        raise ValueError("coverage cross-name map names an unknown formal group")

    for definition in FORMAL_COVERAGE_GROUPS:
        trace = COVERAGE_TRACEABILITY[definition.name]
        if float(getattr(definition, "goal", 100.0)) != 100.0:
            raise ValueError(f"{definition.name} goal must stay at 100")
        actual_point_names = tuple(point.name for point in definition.points)
        if actual_point_names != COVERAGE_POINT_NAMES[definition.name]:
            raise ValueError(
                f"{definition.name} point names changed: {actual_point_names}"
            )
        point_descriptions = tuple(
            getattr(point, "description", "") for point in definition.points
        )
        if not point_descriptions:
            raise ValueError(f"{definition.name} has no cover points")
        for point in definition.points:
            for attribute in ("goal", "weight", "bins"):
                if not hasattr(point, attribute):
                    raise ValueError(
                        f"{point.name} is missing Toffee attribute {attribute}"
                    )
            if float(point.goal) != 100.0:
                raise ValueError(f"{point.name} goal must stay at 100")
            if int(point.weight) <= 0:
                raise ValueError(f"{point.name} weight must stay positive")
            if bool(getattr(point, "ignore", False)):
                raise ValueError(f"{point.name} must not be ignored")
            point_bins = point.bins
            if not point_bins:
                raise ValueError(f"{point.name} has no bins")
            for bin_name, bin_def in point_bins.items():
                if hasattr(bin_def, "weight") and int(bin_def.weight) <= 0:
                    raise ValueError(
                        f"{point.name}.{bin_name} weight must stay positive"
                    )
                kind_name = _bin_kind_name(bin_def)
                if kind_name != "normal":
                    raise ValueError(
                        f"{definition.name}.{point.name}.{bin_name} has "
                        f"unexpected bin kind {kind_name!r}; all formal bins "
                        "must remain normal"
                    )
        if not any(trace["checkpoint"] in text for text in point_descriptions):
            raise ValueError(
                f"{definition.name} points do not name {trace['checkpoint']}"
            )
        for requirement in trace["requirements"]:
            if not any(requirement in text for text in point_descriptions):
                raise ValueError(
                    f"{definition.name} points do not name {requirement}"
                )
        if not trace.get("scenarios") or not trace.get("observation"):
            raise ValueError(f"{definition.name} lacks scenario or observation trace")

        actual_cross_names = tuple(cross.name for cross in definition.crosses)
        expected_cross_names = COVERAGE_CROSS_NAMES.get(definition.name, ())
        if actual_cross_names != expected_cross_names:
            raise ValueError(
                f"{definition.name} cross names changed: {actual_cross_names}"
            )
        point_bin_names = {
            point.name: tuple(point.bins.keys()) for point in definition.points
        }
        for cross in definition.crosses:
            if float(getattr(cross, "goal", 100.0)) != 100.0:
                raise ValueError(f"{cross.name} goal must stay at 100")
            if int(getattr(cross, "weight", 1)) <= 0:
                raise ValueError(f"{cross.name} weight must stay positive")
            if int(getattr(cross, "at_least", 1)) != 1:
                raise ValueError(f"{cross.name} must require at least one hit")
            if tuple(getattr(cross, "ignore", ())) or tuple(
                getattr(cross, "illegal", ())
            ):
                raise ValueError(f"{cross.name} must not ignore or reclassify bins")
            for combo in tuple(getattr(cross, "include", ()) or ()):
                if len(combo) != len(cross.points):
                    raise ValueError(f"{cross.name} has an invalid include tuple")
                for point_name, bin_name in zip(cross.points, combo):
                    if bin_name not in point_bin_names[point_name]:
                        raise ValueError(
                            f"{cross.name} references unknown bin {bin_name}"
                        )

    for scenario, gap in DEFERRED_COVERAGE_GAPS.items():
        if gap.get("status") != "gap" or not gap.get("reason") or not gap.get("next_action"):
            raise ValueError(f"{scenario} must remain an actionable gap")


def instantiate_formal_groups(prefix: str = "reri_error_adapter") -> dict[str, Any]:
    """Instantiate every formal group for one real execution backend."""

    return {
        definition.name: definition.instantiate(f"{prefix}.{definition.name}")
        for definition in FORMAL_COVERAGE_GROUPS
    }


def instantiate_selftest_group() -> Any:
    """Instantiate the auxiliary group without entering formal coverage."""

    return SELFTEST_COVERAGE.instantiate(
        "reri_error_adapter.selftest.aux", capture=False
    )


def _sample(group: Any, values: Mapping[str, int]) -> None:
    """Sample one already-observed, already-checked snapshot."""

    group.sample(dict(values))


def sample_tl_channel(
    group: Any,
    *,
    a_valid: int,
    d_ready: int,
    request_kind: int,
    d_valid: int,
    response_opcode: int,
    size: int,
    source: int,
    response_count: int,
) -> None:
    """Sample one TL A/D observation made from the real DUT pins."""

    handshake = (int(bool(a_valid)) << 1) | int(bool(d_ready))
    if source == 0:
        source_class = 0
    elif source == 1:
        source_class = 1
    elif source == 31:
        source_class = 3
    else:
        source_class = 2
    response_pair = 1 if response_count == 1 else 0
    _sample(
        group,
        {
            "handshake": handshake,
            "request_kind": request_kind,
            "d_valid": int(bool(d_valid)),
            "response_opcode": response_opcode,
            "size": size,
            "source_class": source_class,
            "response_pair": response_pair,
        },
    )


def sample_tl_decode(
    group: Any,
    *,
    address_class: int,
    window_select: int,
    record_slot: int,
    opcode_class: int,
) -> None:
    """Sample one decoded TL request from a real monitor snapshot."""

    _sample(
        group,
        {
            "address_class": address_class,
            "window_select": window_select,
            "record_slot": record_slot,
            "opcode_class": opcode_class,
        },
    )


def sample_tl_write(
    group: Any,
    *,
    mask: int,
    write_target: int,
    accepted: bool,
    byte_effects: Iterable[int],
) -> None:
    """Sample a real write attempt and each independently checked byte effect."""

    effects = tuple(dict.fromkeys(int(value) for value in byte_effects))
    if not effects:
        effects = (0,)
    for effect in effects:
        _sample(
            group,
            {
                "mask": mask,
                "write_target": write_target,
                "acceptance": int(bool(accepted)),
                "byte_effect": effect,
            },
        )


def sample_err_enable(
    group: Any,
    *,
    source: int,
    severity: int,
    enable: int,
    outcome: int,
) -> None:
    """Sample one real error-source probe after comparing all slots."""

    _sample(
        group,
        {
            "source": source,
            "severity": severity,
            "enable": int(bool(enable)),
            "outcome": outcome,
        },
    )


def sample_err_route(
    group: Any,
    *,
    source: int,
    error_source: int,
    routed_slot: int,
    severity: int,
    non_target_clean: bool,
) -> None:
    """Sample one real single-source event after checking every slot."""

    _sample(
        group,
        {
            "source": source,
            "error_source": error_source,
            "routed_slot": routed_slot,
            "severity": severity,
            "non_target_clean": int(bool(non_target_clean)),
        },
    )


def sample_err_priority(
    group: Any,
    *,
    previous_class: int,
    new_severity: int,
    transition: int,
    address_overwrite: bool,
    mo_observed: bool,
) -> None:
    """Sample one checked severity-history transition."""

    _sample(
        group,
        {
            "previous_class": previous_class,
            "new_severity": new_severity,
            "transition": transition,
            "address_overwrite": int(bool(address_overwrite)),
            "mo_observed": int(bool(mo_observed)),
        },
    )


def sample_err_count(
    group: Any,
    *,
    event_class: int,
    count_enable: bool,
    count_bucket: int,
    overflow: bool,
    incremented: bool,
) -> None:
    """Sample one checked CE counter observation."""

    _sample(
        group,
        {
            "event_class": event_class,
            "count_enable": int(bool(count_enable)),
            "count_bucket": count_bucket,
            "overflow": int(bool(overflow)),
            "incremented": int(bool(incremented)),
        },
    )


def sample_csr_map(
    group: Any,
    *,
    access_kind: int,
    record_slot: int,
    offset: int,
    non_target_clean: bool,
) -> None:
    """Sample one checked CSR map access."""

    _sample(
        group,
        {
            "access_kind": access_kind,
            "record_slot": record_slot,
            "offset": offset,
            "non_target_clean": int(bool(non_target_clean)),
        },
    )


def sample_csr_fields(
    group: Any,
    *,
    field: int,
    pattern: int,
    occupancy: int,
    accepted: bool,
) -> None:
    """Sample one checked CSR field write and occupancy outcome."""

    _sample(
        group,
        {
            "field": field,
            "pattern": pattern,
            "occupancy": occupancy,
            "write_outcome": 0 if accepted else 1,
        },
    )


def sample_csr_inject(
    group: Any,
    *,
    eid_value: int,
    phase: int,
    occupancy: int,
    eid_write: bool,
) -> None:
    """Sample one checked EID injection observation."""

    _sample(
        group,
        {
            "eid_value": eid_value,
            "phase": phase,
            "occupancy": occupancy,
            "eid_write": int(bool(eid_write)),
        },
    )


def sample_notify(
    group: Any,
    *,
    notify_class: int,
    nmi: bool,
    extern_irq: bool,
    scope: int,
    history: int,
) -> None:
    """Sample one checked interrupt aggregation/clear observation."""

    _sample(
        group,
        {
            "notify_class": notify_class,
            "nmi": int(bool(nmi)),
            "extern_irq": int(bool(extern_irq)),
            "scope": scope,
            "history": history,
        },
    )


def sample_reset_state(
    group: Any,
    *,
    phase: int,
    observed_conditions: Iterable[int],
) -> None:
    """Sample one reset phase and each independently checked state condition."""

    conditions = tuple(dict.fromkeys(int(value) for value in observed_conditions))
    if not conditions:
        conditions = (0,)
    for condition in conditions:
        _sample(
            group,
            {
                "phase": phase,
                "observed_condition": condition,
            },
        )


def sample_reset_cancel(
    group: Any,
    *,
    precondition: int,
    cancel_effect: int,
) -> None:
    """Sample a contract-authorized reset-cancellation observation."""

    _sample(
        group,
        {
            "precondition": precondition,
            "cancel_effect": cancel_effect,
        },
    )


def sample_addr_canonical(
    group: Any,
    *,
    window_select: int,
    canonical_class: int,
    aligned: bool,
    high_zero: bool,
    side_effect_clean: bool,
) -> None:
    """Sample one checked canonical/address-window observation."""

    _sample(
        group,
        {
            "window_select": window_select,
            "canonical_class": canonical_class,
            "alignment": 0 if aligned else 1,
            "high_address": 0 if high_zero else 1,
            "side_effect_clean": int(bool(side_effect_clean)),
        },
    )


def sample_addr_alias(
    group: Any,
    *,
    alias_kind: int,
    aliases_target: bool,
) -> None:
    """Sample a contract-authorized address-alias observation."""

    _sample(
        group,
        {
            "alias_kind": alias_kind,
            "observed_match": int(bool(aliases_target)),
        },
    )


def sample_reserved_access(
    group: Any,
    *,
    access_kind: int,
    response_class: int,
    write_modified: bool,
) -> None:
    """Sample a contract-authorized reserved/illegal access observation."""

    _sample(
        group,
        {
            "access_kind": access_kind,
            "response_class": response_class,
            "write_side_effect": int(bool(write_modified)),
        },
    )


__all__ = [
    "ADDR_ALIAS_COVERAGE",
    "ADDR_CANONICAL_COVERAGE",
    "ADDR_ADDRESS",
    "ADDR_CONTROL",
    "ADDR_HEAD",
    "ADDR_RESERVED_18",
    "ADDR_RESERVED_20",
    "ADDR_RESERVED_HEAD_WINDOW",
    "ADDR_RESERVED_SLOT_TAIL",
    "ADDR_STATUS",
    "ADDR_TIMESTAMP",
    "ADDR_UNMAPPED",
    "ADDR_WINDOW_OUTSIDE",
    "COVERAGE_CROSS_NAMES",
    "COVERAGE_POINT_NAMES",
    "COVERAGE_TRACEABILITY",
    "CSR_FIELDS_COVERAGE",
    "CSR_INJECT_COVERAGE",
    "CSR_MAP_COVERAGE",
    "DEFERRED_COVERAGE_GAPS",
    "ERR_COUNT_COVERAGE",
    "ERR_ENABLE_COVERAGE",
    "ERR_PRIORITY_COVERAGE",
    "ERR_ROUTE_COVERAGE",
    "FORMAL_COVERAGE_GROUPS",
    "NOTIFY_COVERAGE",
    "RESERVED_ACCESS_COVERAGE",
    "RESET_CANCEL_COVERAGE",
    "RESET_STATE_COVERAGE",
    "SEVERITY_CE",
    "SEVERITY_NONE",
    "SEVERITY_UEC",
    "SEVERITY_UED",
    "SELFTEST_COVERAGE",
    "TL_CHANNEL_COVERAGE",
    "TL_DECODE_COVERAGE",
    "TL_WRITE_COVERAGE",
    "instantiate_formal_groups",
    "instantiate_selftest_group",
    "sample_addr_alias",
    "sample_addr_canonical",
    "sample_csr_fields",
    "sample_csr_inject",
    "sample_csr_map",
    "sample_err_count",
    "sample_err_enable",
    "sample_err_priority",
    "sample_err_route",
    "sample_notify",
    "sample_reserved_access",
    "sample_reset_cancel",
    "sample_reset_state",
    "sample_tl_channel",
    "sample_tl_decode",
    "sample_tl_write",
    "validate_coverage_model",
]
