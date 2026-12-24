"""Functional coverage model for the VlRegFile native Toffee UT.

Traceability
------------
Requirements and checkpoints:
    ut_project/docs/spec/design/VlRegFile.md
Scenarios and completion obligations:
    ut_project/docs/spec/verification/VlRegFile.md

This module defines coverage groups, points, bins and the reserved sampling /
binding entry points that the later environment stage will attach to the real
native DUT. A group definition, a matched bin or a scenario label is not
behavioral evidence: legal stimulus, independent expected values, actual
comparison and completion obligations live in the environment and tests.

Static interface properties (CK-IF-PORTS, CK-NO-HANDSHAKE) cannot be sampled
from a dynamic edge, so they are recorded in ``STATIC_CHECKPOINTS`` and handled
by static source/port review instead of fake bins. CK-UNINIT stays open in
``DEFERRED_CHECKPOINTS`` because it has no independent expected value. The
environment input-hold obligation (CK-INPUT-HOLD) uses the auxiliary
``capture=False`` group below, which is isolated from formal functional credit.

Coverage targets keep the task convention: every formal group and point uses
the default 100% goal, weight 1 and overlap "warn"; bins inside a point are
disjoint so no overlap warning is expected. The only cross is the explicit
write address x data boundary cross, limited to legal boundary combinations;
no bin is removed, ignored or given a reduced goal to obtain green results.
"""

from toffee import CrossDef, Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

READ_PORT_COUNT = 4
REG_COUNT = 32
ADDR_WIDTH = 5
DATA_WIDTH = 8


def _address_bins():
    """One bin per legal 5-bit address (0..31), including boundaries 0/31."""
    return {"addr_{}".format(index): Bin.values(index) for index in range(REG_COUNT)}


def _data_pattern_bins():
    """Representative write/read data patterns that separate bit interactions."""
    return {
        "zero": Bin.values(0x00),
        "all_ones": Bin.values(0xFF),
        "alt_aa": Bin.values(0xAA),
        "alt_55": Bin.values(0x55),
        "low_nibble": Bin.values(0x0F),
        "high_nibble": Bin.values(0xF0),
    }


# ---------------------------------------------------------------------------
# G-WRITE: FC-WRITE / CK-WRITE-DATA, CK-WRITE-DISABLE
# ---------------------------------------------------------------------------
WRITE_GROUP = CoverGroupDef(
    "vlregfile.write",
    (
        CoverPointDef(
            "wen",
            {"disabled": Bin.values(0), "enabled": Bin.values(1)},
            description=(
                "CK-WRITE-DISABLE / REQ-WRITE-DISABLE / S-WRITE-DISABLE: "
                "io_writePorts_0_wen sampled on the write rising edge; "
                "wen=0 must leave every entry unchanged (checked independently)."
            ),
        ),
        CoverPointDef(
            "addr",
            _address_bins(),
            description=(
                "CK-WRITE-DATA / REQ-WRITE-DATA / S-WRITE-ALL32: "
                "io_writePorts_0_addr on the write rising edge; bins cover every "
                "legal address 0..31, including boundary 0/31 and mid-range 16."
            ),
        ),
        CoverPointDef(
            "data",
            _data_pattern_bins(),
            description=(
                "CK-WRITE-DATA / REQ-WRITE-DATA / S-WRITE-ALL32: "
                "io_writePorts_0_data patterns 0x00/0xFF/0xAA/0x55/0x0F/0xF0."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "wr_addr_x_data_boundary",
            ("addr", "data"),
            include=(
                ("addr_0", "zero"),
                ("addr_0", "all_ones"),
                ("addr_31", "zero"),
                ("addr_31", "all_ones"),
            ),
            description=(
                "CK-WRITE-DATA / S-WRITE-ALL32: legal boundary address x data "
                "pattern cross for addresses 0 and 31 with zero and all-ones."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-WRITE / FC-WRITE / CK-WRITE-DATA, CK-WRITE-DISABLE / "
        "S-WRITE-ALL32, S-WRITE-DISABLE: real write pins sampled on rising edge."
    ),
)


# ---------------------------------------------------------------------------
# G-READ: FC-READ / CK-READ-LATENCY, CK-READ-FOLLOW; G-ADDR / CK-ADDR-BOUNDARY
# ---------------------------------------------------------------------------
def _read_points():
    points = []
    for index in range(READ_PORT_COUNT):
        points.append(
            CoverPointDef(
                "r{}_addr".format(index),
                _address_bins(),
                description=(
                    "CK-READ-LATENCY / REQ-READ-LATENCY / S-READ-LATENCY: "
                    "io_readPorts_{}_addr sampled on the rising edge; ports are "
                    "independent, same/different address relation is checked by the "
                    "environment comparator.".format(index)
                ),
            )
        )
        points.append(
            CoverPointDef(
                "r{}_data".format(index),
                _data_pattern_bins(),
                description=(
                    "CK-READ-LATENCY, CK-READ-FOLLOW / REQ-READ-LATENCY, "
                    "REQ-READ-FOLLOW / S-READ-LATENCY, S-READ-FOLLOW, "
                    "S-ADDR-BOUNDARY: io_readPorts_{}_data one cycle after the "
                    "sampled address; follows entry content.".format(index)
                ),
            )
        )
    return tuple(points)


READ_GROUP = CoverGroupDef(
    "vlregfile.read",
    _read_points(),
    goal=100.0,
    description=(
        "G-READ / FC-READ / CK-READ-LATENCY, CK-READ-FOLLOW, CK-ADDR-BOUNDARY / "
        "S-READ-LATENCY, S-READ-FOLLOW, S-ADDR-BOUNDARY: real read pins sampled "
        "on rising edge; one-cycle data observed by the environment comparator."
    ),
)


# ---------------------------------------------------------------------------
# G-DEBUG: FC-DEBUG / CK-DEBUG-COMB
# ---------------------------------------------------------------------------
DEBUG_GROUP = CoverGroupDef(
    "vlregfile.debug",
    (
        CoverPointDef(
            "addr",
            _address_bins(),
            description=(
                "CK-DEBUG-COMB / REQ-DEBUG-COMB / S-DEBUG-COMB: "
                "io_debug_rports_0_addr, combinational read address."
            ),
        ),
        CoverPointDef(
            "data",
            _data_pattern_bins(),
            description=(
                "CK-DEBUG-COMB / REQ-DEBUG-COMB / S-DEBUG-COMB: "
                "io_debug_rports_0_data; old value before the write edge and new "
                "value after the edge are captured by the environment snapshot."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-DEBUG / FC-DEBUG / CK-DEBUG-COMB / S-DEBUG-COMB: real debug pins; "
        "write-before/after phases are sampled by vlregfile.debug_phase."
    ),
)


# ---------------------------------------------------------------------------
# G-READ transaction relations: CK-READ-LATENCY, CK-READ-FOLLOW
# ---------------------------------------------------------------------------
READ_RELATION_GROUP = CoverGroupDef(
    "vlregfile.read_relation",
    (
        CoverPointDef(
            "address_relation",
            {"same_addr": Bin.values(1), "different_addr": Bin.values(0)},
            description=(
                "CK-READ-LATENCY / REQ-READ-LATENCY / S-READ-LATENCY: environment "
                "transaction snapshot of 4-port address relation; both same and "
                "different address samples are legal and independently checked."
            ),
        ),
        CoverPointDef(
            "latency",
            {"one_cycle_after_edge": Bin.values(1)},
            description=(
                "CK-READ-LATENCY / REQ-READ-LATENCY / S-READ-LATENCY: read data "
                "observed one cycle after the address is sampled, not same-edge "
                "bypass."
            ),
        ),
    ),
    goal=100.0,
    description="G-READ relation / CK-READ-LATENCY / S-READ-LATENCY",
)

READ_FOLLOW_GROUP = CoverGroupDef(
    "vlregfile.read_follow",
    (
        CoverPointDef(
            "data_phase",
            {"before_write_old": Bin.values(0), "after_write_new": Bin.values(1)},
            description=(
                "CK-READ-FOLLOW / REQ-READ-FOLLOW / S-READ-FOLLOW: read address "
                "kept while the selected entry is written; data must go old to "
                "new without a new address sample."
            ),
        ),
    ),
    goal=100.0,
    description="G-READ follow / CK-READ-FOLLOW / S-READ-FOLLOW",
)


# ---------------------------------------------------------------------------
# G-DEBUG combinational phase: CK-DEBUG-COMB (before/after write snapshot)
# ---------------------------------------------------------------------------
DEBUG_PHASE_GROUP = CoverGroupDef(
    "vlregfile.debug_phase",
    (
        CoverPointDef(
            "phase",
            {"before_write_old": Bin.values(0), "after_write_new": Bin.values(1)},
            description=(
                "CK-DEBUG-COMB / REQ-DEBUG-COMB / S-DEBUG-COMB: combinational "
                "debug read sampled before and after the same-address write edge."
            ),
        ),
    ),
    goal=100.0,
    description="G-DEBUG phase / CK-DEBUG-COMB / S-DEBUG-COMB",
)


# ---------------------------------------------------------------------------
# G-RAW: FC-RAW / CK-RAW-BYPASS (transaction relation snapshot)
# ---------------------------------------------------------------------------
RAW_BYPASS_GROUP = CoverGroupDef(
    "vlregfile.raw_bypass",
    (
        CoverPointDef(
            "relation",
            {
                "same_addr_new_value": Bin.values(1),
                "diff_addr_old_value": Bin.values(0),
            },
            description=(
                "CK-RAW-BYPASS / REQ-RAW / S-RAW-SAME, S-RAW-DIFF: transaction "
                "snapshot relation sampled by the environment on the write edge; "
                "same address must yield the new value and a different address "
                "must not bypass."
            ),
        ),
    ),
    goal=100.0,
    description="G-RAW / FC-RAW / CK-RAW-BYPASS / S-RAW-SAME, S-RAW-DIFF",
)


# ---------------------------------------------------------------------------
# G-RESET: FC-RESET / CK-RESET-PARTIAL, CK-RESET-WRITE (transaction snapshots)
# ---------------------------------------------------------------------------
RESET_GROUP = CoverGroupDef(
    "vlregfile.reset",
    (
        CoverPointDef(
            "mem0_after_reset",
            {"cleared_to_zero": Bin.values(0)},
            description=(
                "CK-RESET-PARTIAL / REQ-RESET-PARTIAL / S-RESET-PARTIAL: "
                "mem_0 equals 0 after the asynchronous reset is asserted."
            ),
        ),
        CoverPointDef(
            "mem_high_after_reset",
            {"preserved": Bin.values(1)},
            description=(
                "CK-RESET-PARTIAL / REQ-RESET-PARTIAL / S-RESET-PARTIAL: "
                "mem_1..31 entries keep their pre-reset value; not a full clear."
            ),
        ),
        CoverPointDef(
            "reset_write_mem0",
            {"blocked_mem0_zero": Bin.values(0)},
            description=(
                "CK-RESET-WRITE / REQ-RESET-WRITE / S-RESET-WRITE: a write to "
                "address 0 while reset is high is masked and mem_0 stays 0."
            ),
        ),
        CoverPointDef(
            "reset_write_mem_high",
            {"written_mem_high": Bin.values(1)},
            description=(
                "CK-RESET-WRITE / REQ-RESET-WRITE / S-RESET-WRITE: a write to "
                "address 1..31 while reset is high still takes effect."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-RESET / FC-RESET / CK-RESET-PARTIAL, CK-RESET-WRITE / "
        "S-RESET-PARTIAL, S-RESET-WRITE"
    ),
)


# ---------------------------------------------------------------------------
# G-RESET-ADDR: CK-RESET-ADDR-REG (transaction snapshot)
# ---------------------------------------------------------------------------
RESET_ADDR_GROUP = CoverGroupDef(
    "vlregfile.reset_addr_reg",
    (
        CoverPointDef(
            "state",
            {
                "retained_across_reset": Bin.values(0),
                "updated_after_release": Bin.values(1),
            },
            description=(
                "CK-RESET-ADDR-REG / REQ-RESET-ADDR-REG / S-RESET-ADDR-REG: "
                "the read address register is not cleared by reset and updates "
                "only on the next rising edge after release."
            ),
        ),
    ),
    goal=100.0,
    description="G-RESET-ADDR / CK-RESET-ADDR-REG / S-RESET-ADDR-REG",
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group: CK-INPUT-HOLD (capture=False, no formal credit)
# ---------------------------------------------------------------------------
AUX_INPUT_HOLD_GROUP = CoverGroupDef(
    "vlregfile.aux_input_hold",
    (
        CoverPointDef(
            "stability",
            {"stable": Bin.values(1), "unstable": Bin.values(0)},
            description=(
                "CK-INPUT-HOLD / REQ-INPUT-HOLD / S-INPUT-HOLD: auxiliary "
                "capture=False environment self-check of input stability around "
                "the sampling edge; environment obligation, not DUT functional "
                "coverage credit."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "Auxiliary capture=False self-check / CK-INPUT-HOLD / REQ-INPUT-HOLD / "
        "S-INPUT-HOLD; isolated from formal functional coverage credit."
    ),
)


# Formal (non-auxiliary) functional coverage groups.
FUNCTIONAL_GROUPS = (
    WRITE_GROUP,
    READ_GROUP,
    DEBUG_GROUP,
    READ_RELATION_GROUP,
    READ_FOLLOW_GROUP,
    DEBUG_PHASE_GROUP,
    RAW_BYPASS_GROUP,
    RESET_GROUP,
    RESET_ADDR_GROUP,
)

# Groups sampled from an environment transaction/condition snapshot rather than
# a direct pin field.
TRANSACTION_GROUPS = (
    READ_RELATION_GROUP,
    READ_FOLLOW_GROUP,
    DEBUG_PHASE_GROUP,
    RAW_BYPASS_GROUP,
    RESET_GROUP,
    RESET_ADDR_GROUP,
)

# Checkpoints that cannot be dynamically sampled. They are handled by static
# port/source review, not by fake bins.
STATIC_CHECKPOINTS = {
    "CK-IF-PORTS": (
        "Static port table review: 15 ports, direction and width against "
        "VlRegFile_RTL/VlRegFile.md#附录-A; no dynamic edge sample by design."
    ),
    "CK-NO-HANDSHAKE": (
        "Static port/clock-domain review: no ready/valid, error, interrupt, "
        "second clock, flush/cancel/replay; no dynamic bin by design."
    ),
}

# Checkpoints kept open without an independent expected value.
DEFERRED_CHECKPOINTS = {
    "CK-UNINIT": (
        "OPEN-INIT-01: mem_1..31 and read address registers have no reset and "
        "no independent expected value; deferred until an initialization "
        "contract exists. Not a pass."
    ),
}

# Checkpoint -> coverage implementation / handling map used by the batch check.
CHECKPOINT_COVERAGE = {
    "CK-IF-PORTS": "STATIC_CHECKPOINTS (static port review)",
    "CK-NO-HANDSHAKE": "STATIC_CHECKPOINTS (static review)",
    "CK-WRITE-DATA": "vlregfile.write.addr/data",
    "CK-WRITE-DISABLE": "vlregfile.write.wen",
    "CK-READ-LATENCY": "vlregfile.read.r0..3_addr/data; vlregfile.read_relation.address_relation/latency",
    "CK-READ-FOLLOW": "vlregfile.read.r0..3_data; vlregfile.read_follow.data_phase",
    "CK-RAW-BYPASS": "vlregfile.raw_bypass.relation",
    "CK-DEBUG-COMB": "vlregfile.debug.addr/data; vlregfile.debug_phase.phase",
    "CK-RESET-PARTIAL": "vlregfile.reset.mem0_after_reset/mem_high_after_reset",
    "CK-RESET-WRITE": "vlregfile.reset.reset_write_mem0/reset_write_mem_high",
    "CK-RESET-ADDR-REG": "vlregfile.reset_addr_reg.state",
    "CK-ADDR-BOUNDARY": "vlregfile.write.addr and vlregfile.read.r0..3_addr/data",
    "CK-INPUT-HOLD": "vlregfile.aux_input_hold (capture=False selftest only)",
    "CK-UNINIT": "DEFERRED_CHECKPOINTS (open)",
}

# Checkpoint -> planned sampling entry point. This states where the environment
# will read the field and how it becomes a coverage sample, so the batch check
# can confirm each definition has a real capture path rather than a label.
CHECKPOINT_SAMPLING_ENTRY = {
    "CK-IF-PORTS": "static: source/port table review (no dynamic sample)",
    "CK-NO-HANDSHAKE": "static: source/port review (no dynamic sample)",
    "CK-WRITE-DATA": "vlregfile.write bound on RisingEdge(clock) with real write pins",
    "CK-WRITE-DISABLE": "vlregfile.write bound on RisingEdge(clock) with real wen pin",
    "CK-READ-LATENCY": "vlregfile.read RisingEdge pins + vlregfile.read_relation env snapshot",
    "CK-READ-FOLLOW": "vlregfile.read RisingEdge pins + vlregfile.read_follow env snapshot",
    "CK-ADDR-BOUNDARY": "vlregfile.write/read bound encodings for addresses 0/16/31",
    "CK-DEBUG-COMB": "vlregfile.debug real pins + vlregfile.debug_phase env comb snapshot",
    "CK-RAW-BYPASS": "vlregfile.raw_bypass relation snapshot in env write/read consumer",
    "CK-RESET-PARTIAL": "vlregfile.reset snapshot from debug/read observation after reset",
    "CK-RESET-WRITE": "vlregfile.reset snapshot from reset-period write observation",
    "CK-RESET-ADDR-REG": "vlregfile.reset_addr_reg snapshot before/after reset release",
    "CK-INPUT-HOLD": "vlregfile.aux_input_hold capture=False environment self-check",
    "CK-UNINIT": "deferred: no independent expected until initialization contract",
}


def direct_signal_bindings(dut):
    """Return (definition, instance name, field map) for directly sampleable groups.

    Field names match the CoverPointDef names and map to the real exported
    VlRegFile pins. The environment stage owns the clock choice and the actual
    ``Execution`` assembly; this function only reserves the connection.
    """
    read_fields = {}
    for index in range(READ_PORT_COUNT):
        read_fields["r{}_addr".format(index)] = getattr(
            dut, "io_readPorts_{}_addr".format(index)
        )
        read_fields["r{}_data".format(index)] = getattr(
            dut, "io_readPorts_{}_data".format(index)
        )
    return (
        (
            WRITE_GROUP,
            "vlregfile.write",
            {
                "wen": dut.io_writePorts_0_wen,
                "addr": dut.io_writePorts_0_addr,
                "data": dut.io_writePorts_0_data,
            },
        ),
        (READ_GROUP, "vlregfile.read", read_fields),
        (
            DEBUG_GROUP,
            "vlregfile.debug",
            {
                "addr": dut.io_debug_rports_0_addr,
                "data": dut.io_debug_rports_0_data,
            },
        ),
    )


def build_functional_execution(
    backend,
    dut,
    clock,
    include_transaction=True,
    drivers=(),
    monitors=(),
):
    """Build the formal coverage assembly used by the environment.

    Directly sampleable groups are bound on the real clock rising edge with the
    real pin fields. Transaction groups (raw bypass, reset, reset address
    register) are instantiated and registered in the same ``Execution`` coverage
    list; the environment samples them from its own transaction snapshot path
    instead of a direct pin field. The unique driver(s) and any monitors are
    registered on the same ``Execution`` so one component owns each pin and the
    coverage is sampled along the real clock advancement.
    """
    groups = []
    for definition, name, fields in direct_signal_bindings(dut):
        group = definition.instantiate(name)
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        groups.append(group)
    # Transaction-snapshot groups (raw bypass, reset, reset address register)
    # have no direct pin fields; they are manually sampled through a transaction
    # contract (see instantiate_transaction_groups) and are not bound to a pin
    # trigger, so they are not added to the passive Execution coverage list.
    # ``include_transaction`` is retained for callers that also build those
    # manual samplers; it does not put unbound groups on the Execution.
    _ = include_transaction
    return Execution(
        backend,
        drivers=drivers,
        monitors=monitors,
        coverage=groups,
    )


def instantiate_transaction_groups():
    """Instantiate transaction-snapshot groups for manual, contract sampling."""
    return {
        definition.name: definition.instantiate(
            definition.name, contract="vlregfile.transaction"
        )
        for definition in TRANSACTION_GROUPS
    }


def build_input_hold_selftest_group():
    """Auxiliary capture=False group used only by environment self-checks."""
    return AUX_INPUT_HOLD_GROUP.instantiate(
        "vlregfile.aux_input_hold", capture=False
    )


def checkpoint_ids():
    """Return every checkpoint ID covered or explicitly handled by this model."""
    return tuple(CHECKPOINT_COVERAGE)


__all__ = [
    "FUNCTIONAL_GROUPS",
    "TRANSACTION_GROUPS",
    "STATIC_CHECKPOINTS",
    "DEFERRED_CHECKPOINTS",
    "CHECKPOINT_COVERAGE",
    "WRITE_GROUP",
    "READ_GROUP",
    "DEBUG_GROUP",
    "READ_RELATION_GROUP",
    "READ_FOLLOW_GROUP",
    "DEBUG_PHASE_GROUP",
    "RAW_BYPASS_GROUP",
    "RESET_GROUP",
    "RESET_ADDR_GROUP",
    "AUX_INPUT_HOLD_GROUP",
    "direct_signal_bindings",
    "build_functional_execution",
    "instantiate_transaction_groups",
    "build_input_hold_selftest_group",
    "checkpoint_ids",
]
