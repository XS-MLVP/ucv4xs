"""Functional coverage model for the Trace native DUT.

Traceability is kept in the group names, ``description`` strings and
``COVERAGE_TRACEABILITY`` below.  The IDs come from
``docs/spec/design/Trace.md`` (behavior_groups / requirements / checkpoints)
and ``docs/spec/verification/Trace.md`` (scenarios / behavior_matrix).

Sampling rules:

* Direct-signal groups are configured with ``bind(trigger=RisingEdge(clock),
  fields=...)`` and are intended to be handed to ``Execution(backend,
  coverage=[...])``.  They sample once per rising edge.
* Derived transaction groups are instantiated by the Monitor and sampled with
  ``sample(snapshot)`` on the same consumption path that compares the DUT.
  They are not bound to an ``Execution``; each group uses exactly one method.
* ``Trace.interface.no_handshake.selftest`` is an auxiliary group created with
  ``capture=False``.  It is only used for local assertions and never contributes
  to formal functional coverage.
* Open/deferred behavior families have no formal bins because no independent
  oracle exists yet; see ``DEFERRED_COVERAGE``.  They are not claimed covered.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


def _bins_each(prefix: str, values) -> dict:
    """Create one normal bin per integer value."""
    return {f"{prefix}{value}": Bin.values(value) for value in values}


def _point(name: str, bins: dict, source: str, description: str) -> CoverPointDef:
    """Create a 100%-goal cover point whose source is a snapshot field."""
    return CoverPointDef(name, bins, source=source, description=description)


# ---------------------------------------------------------------------------
# Direct-signal coverage groups (bind to Execution)
# ---------------------------------------------------------------------------

INGRESS_VALID = CoverGroupDef(
    "Trace.ingress.valid",
    tuple(
        _point(
            f"block{i}_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            f"block{i}_valid",
            f"CK-INGRESS-CAPTURE / S-INGRESS-CAPTURE: rob.blocks[{i}].valid sampled on rising edge",
        )
        for i in range(8)
    ),
    description="G-INGRESS TR-INGRESS CK-INGRESS-CAPTURE S-INGRESS-CAPTURE; direct signal bind",
)

OUTPUT_VALID = CoverGroupDef(
    "Trace.output.valid",
    tuple(
        _point(
            f"pc{k}_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            f"pc{k}_valid",
            f"CK-OUTPUT-MAPPING / S-OUTPUT-MAPPING: pcMem.blocks[{k}].valid on the dequeue window",
        )
        for k in range(3)
    )
    + tuple(
        _point(
            f"enc{k}_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            f"enc{k}_valid",
            f"CK-OUTPUT-MAPPING / S-OUTPUT-MAPPING: encoder.blocks[{k}].valid one cycle later",
        )
        for k in range(3)
    ),
    description="G-OUTPUT TR-OUTPUT CK-OUTPUT-MAPPING S-OUTPUT-MAPPING; direct signal bind",
)

BACKPRESSURE_CONTROL = CoverGroupDef(
    "Trace.backpressure.control",
    (
        _point(
            "enable",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "enable",
            "CK-COMMIT-BACKPRESSURE / S-BP-FORMULA S-BP-ENABLE-FALL: encoder.enable",
        ),
        _point(
            "stall",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "stall",
            "CK-COMMIT-BACKPRESSURE / S-BP-FORMULA S-BP-ENABLE-FALL: encoder.stall",
        ),
        _point(
            "commit",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "commit",
            "CK-COMMIT-BACKPRESSURE / S-BP-FORMULA S-BP-ENABLE-FALL: registered rob.commit",
        ),
    ),
    description="G-BACKPRESSURE TR-BACKPRESSURE CK-COMMIT-BACKPRESSURE S-BP-FORMULA S-BP-ENABLE-FALL; direct signal bind",
)

RESET_CONTROL = CoverGroupDef(
    "Trace.reset.control",
    (
        _point(
            "reset",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "reset",
            "CK-RESET-RECOVERY / S-RESET-CLEAR: asynchronous reset level at the rising edge",
        ),
        _point(
            "commit",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "commit",
            "CK-RESET-RECOVERY / S-RESET-CLEAR: rob.commit after reset assertion/release",
        ),
    ),
    description="G-RESET TR-RESET CK-RESET-RECOVERY S-RESET-CLEAR; direct signal bind",
)

DIRECT_GROUP_DEFINITIONS = {
    "ingress_valid": INGRESS_VALID,
    "output_valid": OUTPUT_VALID,
    "backpressure_control": BACKPRESSURE_CONTROL,
    "reset_control": RESET_CONTROL,
}


# ---------------------------------------------------------------------------
# Derived transaction coverage groups (Monitor snapshot -> sample)
# ---------------------------------------------------------------------------

INGRESS_CAPTURE = CoverGroupDef(
    "Trace.ingress.capture",
    (
        _point(
            "valid_prefix_len",
            _bins_each("len", range(0, 9)),
            "valid_prefix_len",
            "CK-INGRESS-CAPTURE / S-INGRESS-CAPTURE: legal ROB valid prefix length 0..8",
        ),
        _point(
            "commit_hold",
            {"low": Bin.values(0), "high": Bin.values(1)},
            "commit_hold",
            "CK-INGRESS-CAPTURE / S-INGRESS-HOLD: registered blockRobCommit hold state",
        ),
        _point(
            "hold_transition",
            {
                "new_accept": Bin.values(0),
                "held": Bin.values(1),
                "released": Bin.values(2),
            },
            "hold_transition",
            "CK-INGRESS-CAPTURE / S-INGRESS-HOLD: ingress accept/hold/release history",
        ),
    ),
    description="G-INGRESS TR-INGRESS CK-INGRESS-CAPTURE S-INGRESS-CAPTURE S-INGRESS-HOLD; monitor snapshot sample",
)

GROUP_FORM_CYCLE = CoverGroupDef(
    "Trace.group_form.cycle",
    (
        _point(
            "groups_per_cycle",
            _bins_each("g", range(0, 9)),
            "groups_per_cycle",
            "CK-GROUP-MERGE / S-GROUP-EMPTY S-GROUP-SINGLE S-GROUP-MULTI S-GROUP-MULTI-PER-CYCLE: groups formed per cycle",
        ),
    ),
    description="G-GROUP-FORM TR-GROUP-FORM CK-GROUP-MERGE S-GROUP-EMPTY S-GROUP-SINGLE S-GROUP-MULTI S-GROUP-MULTI-PER-CYCLE; monitor snapshot sample",
)

GROUP_FORM_GROUP = CoverGroupDef(
    "Trace.group_form.group",
    (
        _point(
            "group_block_count",
            _bins_each("n", range(1, 9)),
            "group_block_count",
            "CK-GROUP-MERGE / S-GROUP-SINGLE S-GROUP-MULTI: blocks merged into one group",
        ),
        _point(
            "boundary_reason",
            {"itype_nonzero": Bin.values(0), "tail_valid_end": Bin.values(1)},
            "boundary_reason",
            "CK-GROUP-MERGE / S-GROUP-SINGLE S-GROUP-MULTI: itype nonzero boundary vs last valid block",
        ),
        _point(
            "group_itype",
            {"zero": Bin.values(0), "nonzero": Bin.values(1)},
            "group_itype",
            "CK-GROUP-MERGE / S-GROUP-SINGLE S-GROUP-MULTI: boundary block itype class",
        ),
        _point(
            "group_ilastsize",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            "group_ilastsize",
            "CK-GROUP-MERGE / S-GROUP-SINGLE S-GROUP-MULTI: boundary block ilastsize",
        ),
        _point(
            "iretire_sum_class",
            {
                "zero": Bin.values(0),
                "single": Bin.range(1, 31),
                "multi": Bin.range(32, 247),
                "max248": Bin.values(248),
            },
            "iretire_sum_class",
            "CK-GROUP-MERGE / S-GROUP-MULTI: group iretire sum classes including the 8-bit maximum 248",
        ),
    ),
    description="G-GROUP-FORM TR-GROUP-FORM CK-GROUP-MERGE S-GROUP-SINGLE S-GROUP-MULTI; monitor snapshot sample per formed group",
)

BUFFER = CoverGroupDef(
    "Trace.buffer",
    (
        _point(
            "occupancy_after",
            _bins_each("occ", range(0, 9)),
            "occupancy_after",
            "CK-ENQUEUE-CAPACITY / S-BUFFER-EMPTY S-BUFFER-PARTIAL S-BUFFER-FULL S-BUFFER-WRAP: occupied entries after the enqueue update and before the same-cycle dequeue",
        ),
        _point(
            "enqueue_count",
            _bins_each("enq", range(0, 9)),
            "enqueue_count",
            "CK-ENQUEUE-CAPACITY / S-BUFFER-EMPTY S-BUFFER-PARTIAL S-BUFFER-FULL: groups enqueued per cycle",
        ),
        _point(
            "dequeue_count",
            _bins_each("deq", range(0, 4)),
            "dequeue_count",
            "CK-ENQUEUE-CAPACITY / S-DEQUEUE-COMPETE: groups dequeued per cycle",
        ),
        _point(
            "same_cycle",
            {
                "none": Bin.values(0),
                "enqueue_only": Bin.values(1),
                "dequeue_only": Bin.values(2),
                "both": Bin.values(3),
            },
            "same_cycle",
            "CK-ENQUEUE-CAPACITY / S-DEQUEUE-COMPETE: same-cycle enqueue/dequeue competition",
        ),
        _point(
            "wrap",
            {"no_wrap": Bin.values(0), "wrap": Bin.values(1)},
            "wrap",
            "CK-ENQUEUE-CAPACITY / S-BUFFER-WRAP: write pointer wrap over a drained entry",
        ),
    ),
    description="G-BUFFER TR-BUFFER-CAPACITY CK-ENQUEUE-CAPACITY S-BUFFER-EMPTY S-BUFFER-PARTIAL S-BUFFER-FULL S-BUFFER-WRAP S-DEQUEUE-COMPETE; monitor snapshot sample",
)

DEQUEUE = CoverGroupDef(
    "Trace.dequeue",
    (
        _point(
            "valid_slots",
            _bins_each("slots", range(0, 4)),
            "valid_slots",
            "CK-DEQUEUE-ORDER / S-DEQUEUE-SLOTS S-DEQUEUE-NO-BYPASS S-DEQUEUE-COMPETE: valid slots in the 3-slot window",
        ),
        _point(
            "compete_class",
            {"no_compete": Bin.values(0), "enqueue_dequeue": Bin.values(1)},
            "compete_class",
            "CK-DEQUEUE-ORDER / S-DEQUEUE-COMPETE: same-cycle enqueue and dequeue",
        ),
    ),
    description="G-DEQUEUE TR-DEQUEUE CK-DEQUEUE-ORDER S-DEQUEUE-SLOTS S-DEQUEUE-NO-BYPASS S-DEQUEUE-COMPETE; monitor snapshot sample",
)

OUTPUT_MAPPING = CoverGroupDef(
    "Trace.output.mapping",
    (
        _point(
            "pc_slot_class",
            _bins_each("pc", range(0, 4)),
            "pc_slot_class",
            "CK-OUTPUT-MAPPING / S-OUTPUT-MAPPING: pcMem valid slots in the dequeue window",
        ),
        _point(
            "encoder_slot_class",
            _bins_each("enc", range(0, 4)),
            "encoder_slot_class",
            "CK-OUTPUT-MAPPING / S-OUTPUT-MAPPING: encoder valid slots one cycle after the window",
        ),
    ),
    description="G-OUTPUT TR-OUTPUT CK-OUTPUT-MAPPING S-OUTPUT-MAPPING; monitor snapshot sample",
)

BACKPRESSURE = CoverGroupDef(
    "Trace.backpressure",
    (
        _point(
            "bp_condition",
            {
                "enable0_stall0_empty": Bin.values(0),
                "enable0_stall0_nonempty": Bin.values(1),
                "enable0_stall1_empty": Bin.values(2),
                "enable0_stall1_nonempty": Bin.values(3),
                "enable1_stall0_empty": Bin.values(4),
                "enable1_stall0_nonempty": Bin.values(5),
                "enable1_stall1_empty": Bin.values(6),
                "enable1_stall1_nonempty": Bin.values(7),
            },
            "bp_condition",
            "CK-COMMIT-BACKPRESSURE / S-BP-FORMULA: enable x stall x occupancy empty/nonempty",
        ),
        _point(
            "enable_fall",
            {"steady": Bin.values(0), "fall_1to0": Bin.values(1)},
            "enable_fall",
            "CK-COMMIT-BACKPRESSURE / S-BP-ENABLE-FALL: enable 1->0 transition uses the previous registered value",
        ),
    ),
    description="G-BACKPRESSURE TR-BACKPRESSURE CK-COMMIT-BACKPRESSURE S-BP-FORMULA S-BP-ENABLE-FALL; monitor snapshot sample",
)

RESET_RECOVERY = CoverGroupDef(
    "Trace.reset.recovery",
    (
        _point(
            "reset_phase",
            {
                "asserted": Bin.values(0),
                "release_first_edge": Bin.values(1),
                "running": Bin.values(2),
            },
            "reset_phase",
            "CK-RESET-RECOVERY / S-RESET-CLEAR: reset asserted, release first edge, or normal running",
        ),
    ),
    description="G-RESET TR-RESET CK-RESET-RECOVERY S-RESET-CLEAR; monitor snapshot sample",
)

MANUAL_GROUP_DEFINITIONS = {
    "ingress_capture": INGRESS_CAPTURE,
    "group_form_cycle": GROUP_FORM_CYCLE,
    "group_form_group": GROUP_FORM_GROUP,
    "buffer": BUFFER,
    "dequeue": DEQUEUE,
    "output_mapping": OUTPUT_MAPPING,
    "backpressure": BACKPRESSURE,
    "reset_recovery": RESET_RECOVERY,
}


# ---------------------------------------------------------------------------
# Auxiliary capture=False self-check group
# ---------------------------------------------------------------------------

INTERFACE_SELFTEST = CoverGroupDef(
    "Trace.interface.no_handshake.selftest",
    (
        _point(
            "ready_ports",
            {"absent": Bin.values(0), "present": Bin.values(1)},
            "ready_ports",
            "CK-NO-HANDSHAKE / S-NO-HANDSHAKE: pcMem/encoder have no ready port",
        ),
        _point(
            "flush_replay_cancel_ports",
            {"absent": Bin.values(0), "present": Bin.values(1)},
            "flush_replay_cancel_ports",
            "CK-NO-HANDSHAKE / S-NO-HANDSHAKE: rob input has no flush/replay/cancel port",
        ),
        _point(
            "commit_is_registered",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            "commit_is_registered",
            "CK-NO-HANDSHAKE / S-NO-HANDSHAKE: rob.commit is registered backpressure, not a handshake",
        ),
    ),
    description="G-OUTPUT CK-NO-HANDSHAKE S-NO-HANDSHAKE; capture=False auxiliary self-check",
)


# ---------------------------------------------------------------------------
# Sampling helpers
# ---------------------------------------------------------------------------

HOLD_NEW_ACCEPT = 0
HOLD_HELD = 1
HOLD_RELEASED = 2

BOUNDARY_ITYPE_NONZERO = 0
BOUNDARY_TAIL_VALID_END = 1

SAME_CYCLE_NONE = 0
SAME_CYCLE_ENQUEUE_ONLY = 1
SAME_CYCLE_DEQUEUE_ONLY = 2
SAME_CYCLE_BOTH = 3

RESET_ASSERTED = 0
RESET_RELEASE_FIRST_EDGE = 1
RESET_RUNNING = 2


def bind_direct_coverage(clock, dut) -> list:
    """Instantiate and bind the direct-signal groups for ``Execution``."""
    groups = []

    ingress = INGRESS_VALID.instantiate(INGRESS_VALID.name)
    ingress.bind(
        trigger=RisingEdge(clock),
        fields={
            f"block{i}_valid": getattr(dut, f"io_in_fromRob_blocks_{i}_valid")
            for i in range(8)
        },
        strategy="auto",
    )
    groups.append(ingress)

    output = OUTPUT_VALID.instantiate(OUTPUT_VALID.name)
    output_fields = {
        f"pc{k}_valid": getattr(dut, f"io_out_toPcMem_blocks_{k}_valid")
        for k in range(3)
    }
    output_fields.update(
        {
            f"enc{k}_valid": getattr(dut, f"io_out_toEncoder_blocks_{k}_valid")
            for k in range(3)
        }
    )
    output.bind(trigger=RisingEdge(clock), fields=output_fields, strategy="auto")
    groups.append(output)

    backpressure = BACKPRESSURE_CONTROL.instantiate(BACKPRESSURE_CONTROL.name)
    backpressure.bind(
        trigger=RisingEdge(clock),
        fields={
            "enable": dut.io_in_fromEncoder_enable,
            "stall": dut.io_in_fromEncoder_stall,
            "commit": dut.io_out_blockRobCommit,
        },
        strategy="auto",
    )
    groups.append(backpressure)

    reset = RESET_CONTROL.instantiate(RESET_CONTROL.name)
    reset.bind(
        trigger=RisingEdge(clock),
        fields={"reset": dut.reset, "commit": dut.io_out_blockRobCommit},
        strategy="auto",
    )
    groups.append(reset)

    return groups


def build_coverage_execution(backend, clock, dut) -> Execution:
    """Create an Execution carrying only the direct-signal coverage groups."""
    return Execution(backend, coverage=bind_direct_coverage(clock, dut))


def create_manual_groups() -> dict:
    """Create fresh derived groups for the Monitor's transaction path."""
    return {
        key: definition.instantiate(definition.name)
        for key, definition in MANUAL_GROUP_DEFINITIONS.items()
    }


def build_interface_selftest_group():
    """Create the auxiliary capture=False interface group."""
    return INTERFACE_SELFTEST.instantiate(INTERFACE_SELFTEST.name, capture=False)


def iretire_sum_class(total: int) -> int:
    """Map a legal group iretire sum (0..248) to its coverage class."""
    if total == 0:
        return 0
    if 1 <= total <= 31:
        return 1
    if 32 <= total <= 247:
        return 2
    if total == 248:
        return 3
    return 4


def bp_condition_code(enable: int, stall: int, occupancy_nonempty: int) -> int:
    """Encode enable x stall x occupancy nonempty into bins 0..7."""
    return (int(bool(enable)) << 2) | (int(bool(stall)) << 1) | int(bool(occupancy_nonempty))


def sample_ingress_capture(
    group, *, valid_prefix_len: int, commit_hold: int, hold_transition: int
):
    return group.sample(
        {
            "valid_prefix_len": valid_prefix_len,
            "commit_hold": commit_hold,
            "hold_transition": hold_transition,
        }
    )


def sample_group_form_cycle(group, *, groups_per_cycle: int):
    return group.sample({"groups_per_cycle": groups_per_cycle})


def sample_group_form_group(
    group,
    *,
    group_block_count: int,
    boundary_reason: int,
    group_itype: int,
    group_ilastsize: int,
    iretire_sum: int,
):
    return group.sample(
        {
            "group_block_count": group_block_count,
            "boundary_reason": boundary_reason,
            "group_itype": group_itype,
            "group_ilastsize": group_ilastsize,
            "iretire_sum_class": iretire_sum,
        }
    )


def sample_buffer(
    group,
    *,
    occupancy_after: int,
    enqueue_count: int,
    dequeue_count: int,
    same_cycle: int,
    wrap: int,
):
    return group.sample(
        {
            "occupancy_after": occupancy_after,
            "enqueue_count": enqueue_count,
            "dequeue_count": dequeue_count,
            "same_cycle": same_cycle,
            "wrap": wrap,
        }
    )


def sample_dequeue(group, *, valid_slots: int, compete_class: int):
    return group.sample({"valid_slots": valid_slots, "compete_class": compete_class})


def sample_output_mapping(group, *, pc_slot_class: int, encoder_slot_class: int):
    return group.sample(
        {"pc_slot_class": pc_slot_class, "encoder_slot_class": encoder_slot_class}
    )


def sample_backpressure(
    group, *, enable: int, stall: int, occupancy_nonempty: int, enable_fall: int
):
    return group.sample(
        {
            "bp_condition": bp_condition_code(enable, stall, occupancy_nonempty),
            "enable_fall": enable_fall,
        }
    )


def sample_reset_recovery(group, *, reset_phase: int):
    return group.sample({"reset_phase": reset_phase})


# ---------------------------------------------------------------------------
# Traceability and deferred/open coverage
# ---------------------------------------------------------------------------

COVERAGE_TRACEABILITY = {
    "Trace.ingress.valid": {
        "behavior_group": "G-INGRESS",
        "checkpoint": "CK-INGRESS-CAPTURE",
        "scenarios": ("S-INGRESS-CAPTURE",),
        "sampling": "bind",
        "observation": "rob.blocks[0..7].valid at the rising edge",
        "stimulus": "S-INGRESS-CAPTURE legal ROB prefix history",
        "comparator": "independent ingress history model in the scoreboard",
    },
    "Trace.ingress.capture": {
        "behavior_group": "G-INGRESS",
        "checkpoint": "CK-INGRESS-CAPTURE",
        "scenarios": ("S-INGRESS-CAPTURE", "S-INGRESS-HOLD"),
        "sampling": "monitor",
        "observation": "pcMem.blocks[k].valid/bits_ftqIdx_value, encoder.blocks[k] fields, rob.commit",
        "stimulus": "S-INGRESS-CAPTURE / S-INGRESS-HOLD legal ROB prefix history",
        "comparator": "independent ingress history model in the scoreboard",
    },
    "Trace.group_form.cycle": {
        "behavior_group": "G-GROUP-FORM",
        "checkpoint": "CK-GROUP-MERGE",
        "scenarios": (
            "S-GROUP-EMPTY",
            "S-GROUP-SINGLE",
            "S-GROUP-MULTI",
            "S-GROUP-MULTI-PER-CYCLE",
        ),
        "sampling": "monitor",
        "observation": "number of groups formed from the sampled ROB prefix",
        "stimulus": "S-GROUP-* legal ROB prefix history",
        "comparator": "independent group-boundary model in the scoreboard",
    },
    "Trace.group_form.group": {
        "behavior_group": "G-GROUP-FORM",
        "checkpoint": "CK-GROUP-MERGE",
        "scenarios": ("S-GROUP-SINGLE", "S-GROUP-MULTI"),
        "sampling": "monitor",
        "observation": "pcMem.blocks[k].bits_ftqIdx_value and encoder.blocks[k] group fields",
        "stimulus": "S-GROUP-SINGLE / S-GROUP-MULTI legal ROB prefix history",
        "comparator": "independent group-boundary and iretire-sum model in the scoreboard",
    },
    "Trace.buffer": {
        "behavior_group": "G-BUFFER",
        "checkpoint": "CK-ENQUEUE-CAPACITY",
        "scenarios": (
            "S-BUFFER-EMPTY",
            "S-BUFFER-PARTIAL",
            "S-BUFFER-FULL",
            "S-BUFFER-WRAP",
            "S-DEQUEUE-COMPETE",
        ),
        "sampling": "monitor",
        "observation": "output valid slots, rob.commit and independent occupancy model",
        "stimulus": "S-BUFFER-* and S-DEQUEUE-COMPETE legal histories",
        "comparator": "independent ring-buffer occupancy model in the scoreboard",
    },
    "Trace.dequeue": {
        "behavior_group": "G-DEQUEUE",
        "checkpoint": "CK-DEQUEUE-ORDER",
        "scenarios": (
            "S-DEQUEUE-SLOTS",
            "S-DEQUEUE-NO-BYPASS",
            "S-DEQUEUE-COMPETE",
        ),
        "sampling": "monitor",
        "observation": "pcMem.blocks[0..2] and encoder.blocks[0..2] valid/payload",
        "stimulus": "S-DEQUEUE-* legal histories",
        "comparator": "independent FIFO window model in the scoreboard",
    },
    "Trace.output.valid": {
        "behavior_group": "G-OUTPUT",
        "checkpoint": "CK-OUTPUT-MAPPING",
        "scenarios": ("S-OUTPUT-MAPPING",),
        "sampling": "bind",
        "observation": "pcMem.blocks[0..2].valid and encoder.blocks[0..2].valid",
        "stimulus": "S-OUTPUT-MAPPING valid/invalid dequeue window",
        "comparator": "independent field/phase model in the scoreboard",
    },
    "Trace.output.mapping": {
        "behavior_group": "G-OUTPUT",
        "checkpoint": "CK-OUTPUT-MAPPING",
        "scenarios": ("S-OUTPUT-MAPPING",),
        "sampling": "monitor",
        "observation": "pcMem and encoder valid slot counts with payload fields",
        "stimulus": "S-OUTPUT-MAPPING valid/invalid dequeue window",
        "comparator": "independent field/phase model in the scoreboard",
    },
    "Trace.backpressure.control": {
        "behavior_group": "G-BACKPRESSURE",
        "checkpoint": "CK-COMMIT-BACKPRESSURE",
        "scenarios": ("S-BP-FORMULA", "S-BP-ENABLE-FALL"),
        "sampling": "bind",
        "observation": "encoder.enable/stall and rob.commit at the rising edge",
        "stimulus": "S-BP-FORMULA / S-BP-ENABLE-FALL control sequences",
        "comparator": "independent registered-backpressure model in the scoreboard",
    },
    "Trace.backpressure": {
        "behavior_group": "G-BACKPRESSURE",
        "checkpoint": "CK-COMMIT-BACKPRESSURE",
        "scenarios": ("S-BP-FORMULA", "S-BP-ENABLE-FALL"),
        "sampling": "monitor",
        "observation": "enable/stall/occupancy combination and enable 1->0 transition",
        "stimulus": "S-BP-FORMULA / S-BP-ENABLE-FALL control sequences",
        "comparator": "independent registered-backpressure model in the scoreboard",
    },
    "Trace.reset.control": {
        "behavior_group": "G-RESET",
        "checkpoint": "CK-RESET-RECOVERY",
        "scenarios": ("S-RESET-CLEAR",),
        "sampling": "bind",
        "observation": "reset level and rob.commit at the rising edge",
        "stimulus": "S-RESET-CLEAR reset assertion/release history",
        "comparator": "independent reset model in the scoreboard",
    },
    "Trace.reset.recovery": {
        "behavior_group": "G-RESET",
        "checkpoint": "CK-RESET-RECOVERY",
        "scenarios": ("S-RESET-CLEAR",),
        "sampling": "monitor",
        "observation": "reset phase and first pcMem/encoder output after release",
        "stimulus": "S-RESET-CLEAR reset assertion/release history",
        "comparator": "independent reset model in the scoreboard",
    },
    "Trace.interface.no_handshake.selftest": {
        "behavior_group": "G-OUTPUT",
        "checkpoint": "CK-NO-HANDSHAKE",
        "scenarios": ("S-NO-HANDSHAKE",),
        "sampling": "capture=False selftest",
        "observation": "top-level port list and registered rob.commit",
        "stimulus": "static port inspection",
        "comparator": "port-list assertion in the coverage selftest",
    },
}

DEFERRED_COVERAGE = {
    "G-ENCODING": {
        "checkpoint": "CK-ENCODING-SEMANTICS",
        "scenarios": ("S-ENCODING-SEMANTICS",),
        "status": "deferred",
        "reason": "OPEN-ENCODING-01: no external itype/ftqIdx/ftqOffset/ilastsize encoding specification; expected cannot be independently determined",
        "source": "docs/spec/verification/Trace.md#场景与完成义务",
    },
    "G-ENV-PROTOCOL": {
        "checkpoint": "CK-ENABLE-PROTOCOL",
        "scenarios": ("S-ENABLE-PROTOCOL",),
        "status": "deferred",
        "reason": "OPEN-ENV-01: encoder.enable/stall protocol and enable=0 full-buffer overwrite legality are undefined",
        "source": "docs/spec/verification/Trace.md#场景与完成义务",
    },
    "G-LEGAL-DOMAIN": {
        "checkpoint": "CK-LEGAL-DOMAIN",
        "scenarios": ("S-LEGAL-DOMAIN", "S-LEGAL-DOMAIN-OOD"),
        "status": "deferred",
        "reason": "OPEN-LEGAL-01: contiguous-prefix producer contract is inferred, not confirmed by the ROB owner",
        "source": "docs/spec/verification/Trace.md#场景与完成义务",
    },
    "CK-RESET-OUTPUT": {
        "checkpoint": "CK-RESET-OUTPUT",
        "scenarios": ("S-RESET-OUTPUT",),
        "status": "deferred",
        "reason": "OPEN-RESET-01: acceptable reset coverage window and first-edge output are not independently confirmed",
        "source": "docs/spec/verification/Trace.md#场景与完成义务",
    },
}

FORMAL_GROUP_DEFINITIONS = {
    **DIRECT_GROUP_DEFINITIONS,
    **MANUAL_GROUP_DEFINITIONS,
}

COVERAGE_CROSSES = {
    "Trace.buffer": (
        "same_cycle",
        "enqueue_count",
        "dequeue_count",
        "wrap",
    ),
    "Trace.backpressure": ("bp_condition", "enable_fall"),
    "Trace.dequeue": ("compete_class", "valid_slots"),
    "Trace.output.mapping": ("pc_slot_class", "encoder_slot_class"),
    "Trace.group_form.group": (
        "group_block_count",
        "boundary_reason",
        "iretire_sum_class",
    ),
}

ACTIVE_CHECKPOINTS = {
    "CK-INGRESS-CAPTURE",
    "CK-GROUP-MERGE",
    "CK-ENQUEUE-CAPACITY",
    "CK-DEQUEUE-ORDER",
    "CK-OUTPUT-MAPPING",
    "CK-NO-HANDSHAKE",
    "CK-COMMIT-BACKPRESSURE",
    "CK-RESET-RECOVERY",
}

__all__ = [
    "INGRESS_VALID",
    "OUTPUT_VALID",
    "BACKPRESSURE_CONTROL",
    "RESET_CONTROL",
    "INGRESS_CAPTURE",
    "GROUP_FORM_CYCLE",
    "GROUP_FORM_GROUP",
    "BUFFER",
    "DEQUEUE",
    "OUTPUT_MAPPING",
    "BACKPRESSURE",
    "RESET_RECOVERY",
    "INTERFACE_SELFTEST",
    "DIRECT_GROUP_DEFINITIONS",
    "MANUAL_GROUP_DEFINITIONS",
    "FORMAL_GROUP_DEFINITIONS",
    "COVERAGE_TRACEABILITY",
    "DEFERRED_COVERAGE",
    "COVERAGE_CROSSES",
    "ACTIVE_CHECKPOINTS",
    "bind_direct_coverage",
    "build_coverage_execution",
    "create_manual_groups",
    "build_interface_selftest_group",
    "iretire_sum_class",
    "bp_condition_code",
    "sample_ingress_capture",
    "sample_group_form_cycle",
    "sample_group_form_group",
    "sample_buffer",
    "sample_dequeue",
    "sample_output_mapping",
    "sample_backpressure",
    "sample_reset_recovery",
    "HOLD_NEW_ACCEPT",
    "HOLD_HELD",
    "HOLD_RELEASED",
    "BOUNDARY_ITYPE_NONZERO",
    "BOUNDARY_TAIL_VALID_END",
    "SAME_CYCLE_NONE",
    "SAME_CYCLE_ENQUEUE_ONLY",
    "SAME_CYCLE_DEQUEUE_ONLY",
    "SAME_CYCLE_BOTH",
    "RESET_ASSERTED",
    "RESET_RELEASE_FIRST_EDGE",
    "RESET_RUNNING",
]
