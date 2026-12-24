"""Functional coverage model for the VfRegFile native DUT.

The definitions in this module come from
``docs/spec/design/VfRegFile.md`` (behavior groups, requirements and
checkpoints) and ``docs/spec/verification/VfRegFile.md`` (scenarios and
completion obligations).  Formal groups are sampled from real, independently
compared transactions; the auxiliary self-check group is ``capture=False`` and
is only used for local classifier assertions.

Sampling is manual and transaction based: a monitor that has already compared an
observation calls one of the ``FunctionalCoverage.sample_*`` methods with the
observed port values.  A ``compared`` flag is mandatory so coverage cannot be
credited for an observation that was never compared.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef

DATA_WIDTH = 128
DATA_MASK = (1 << DATA_WIDTH) - 1
ALT_A = int("10" * 64, 2)
ALT_5 = int("01" * 64, 2)

WRITE_PORTS = 7
READ_PORTS = 14


WRITE_ACTIVITY_LABELS = (
    "idle_all_wen0",
    "single_port",
    "multi_distinct_addr",
    "multi_same_addr",
)
WRITE_PAYLOAD_LABELS = ("zero", "all_ones", "alternating", "other", "idle")
READ_PORT_COUNT_LABELS = ("none", "single", "subset", "all_14")
READ_WRITE_RELATION_LABELS = (
    "idle",
    "single_same",
    "multi_same",
    "different",
    "hold_follow",
)
READ_ADDR_SEQUENCE_LABELS = ("first_capture", "new_address", "repeated_address")
DEBUG_WRITE_SCOPE_LABELS = (
    "single",
    "multi_distinct",
    "multi_same_or",
    "idle",
)
DEBUG_INDEX_LABELS = ("all_initialized_indices", "partial_indices")
ADDRESS_CLASS_LABELS = (
    "lower_0x00",
    "upper_0x7f",
    "adjacent_0x01",
    "adjacent_0x7e",
    "interior_0x02_to_0x7d",
)
HOLD_SPAN_LABELS = ("single_idle", "two_plus_idle", "no_idle")
READ_INIT_LABELS = ("initialized", "uninitialized_observed", "not_observed")


def _values(*labels: str) -> dict[str, object]:
    return {label: Bin.values(label) for label in labels}


def _ignored(label: str) -> dict[str, object]:
    return {label: Bin.ignore(Bin.values(label))}


def classify_write_activity(wen_mask: int, addrs) -> str:
    """Classify write activity from the real per-port ``wen``/``addr`` pins.

    ``multi_same_addr`` also covers a mixed transaction in which at least one
    address is written twice: the same-address OR merge is the distinguishing
    observation for R-WRITE-OR.
    """

    enabled = [index for index in range(WRITE_PORTS) if (wen_mask >> index) & 1]
    if not enabled:
        return "idle_all_wen0"
    if len(enabled) == 1:
        return "single_port"
    written = [addrs[index] for index in enabled]
    if len(set(written)) < len(written):
        return "multi_same_addr"
    return "multi_distinct_addr"


def classify_write_payload(wen_mask: int, datas) -> str:
    """Classify the bitwise-OR of the data driven by enabled write ports."""

    enabled = [index for index in range(WRITE_PORTS) if (wen_mask >> index) & 1]
    if not enabled:
        return "idle"
    combined = 0
    for index in enabled:
        combined |= int(datas[index]) & DATA_MASK
    if combined == 0:
        return "zero"
    if combined == DATA_MASK:
        return "all_ones"
    if combined in (ALT_A, ALT_5):
        return "alternating"
    return "other"


def classify_read_port_count(port_count: int) -> str:
    """Classify how many read ports took part in a compared observation."""

    if port_count < 0 or port_count > READ_PORTS:
        raise ValueError(f"read port count out of range: {port_count}")
    if port_count == 0:
        return "none"
    if port_count == 1:
        return "single"
    if port_count < READ_PORTS:
        return "subset"
    return "all_14"


def classify_read_write_relation(
    write_wen_mask: int,
    write_addrs,
    read_addrs,
    captured_mask: int,
) -> str:
    """Classify the same-edge read/write relation for compared read ports.

    ``captured_mask`` marks read ports that captured a new address on this edge.
    A write that hits a previously captured, still-held read address without a
    new capture is ``hold_follow`` (R-READ-FOLLOW).
    """

    enabled = [index for index in range(WRITE_PORTS) if (write_wen_mask >> index) & 1]
    if not enabled:
        return "idle"
    written = [write_addrs[index] for index in enabled]
    written_set = set(written)
    captured_ports = [index for index in range(READ_PORTS) if (captured_mask >> index) & 1]
    captured_addrs = {read_addrs[index] for index in captured_ports}
    if written_set & captured_addrs:
        if len(enabled) >= 2 and len(written_set) == 1:
            return "multi_same"
        return "single_same"
    held_addrs = {
        read_addrs[index]
        for index in range(READ_PORTS)
        if index not in captured_ports
    }
    if written_set & held_addrs:
        return "hold_follow"
    return "different"


def classify_read_addr_sequence(read_addrs, previous_read_addrs) -> str:
    """Classify whether the read address registers captured new values."""

    if previous_read_addrs is None:
        return "first_capture"
    if list(read_addrs) == list(previous_read_addrs):
        return "repeated_address"
    return "new_address"


def classify_debug_write_scope(write_activity: str) -> str:
    """Map the write activity class to the snapshot observation scope."""

    mapping = {
        "single_port": "single",
        "multi_distinct_addr": "multi_distinct",
        "multi_same_addr": "multi_same_or",
        "idle_all_wen0": "idle",
    }
    try:
        return mapping[write_activity]
    except KeyError as exc:
        raise ValueError(f"unknown write activity: {write_activity!r}") from exc


def classify_debug_index_coverage(all_initialized: bool) -> str:
    """Classify whether all written snapshot indices were compared."""

    return "all_initialized_indices" if all_initialized else "partial_indices"


def classify_address(address: int) -> str:
    """Classify a 7-bit address into the boundary equivalence classes."""

    if address == 0x00:
        return "lower_0x00"
    if address == 0x7F:
        return "upper_0x7f"
    if address == 0x01:
        return "adjacent_0x01"
    if address == 0x7E:
        return "adjacent_0x7e"
    if 0x02 <= address <= 0x7D:
        return "interior_0x02_to_0x7d"
    raise ValueError(f"address outside the 7-bit legal domain: {address:#x}")


def classify_hold_span(idle_cycles: int) -> str:
    """Classify the number of consecutive all-wen=0 idle rising edges."""

    if idle_cycles < 0:
        raise ValueError(f"idle cycle count must not be negative: {idle_cycles}")
    if idle_cycles == 0:
        return "no_idle"
    if idle_cycles == 1:
        return "single_idle"
    return "two_plus_idle"


def classify_read_init_state(initialized) -> str:
    """Classify the initialization precondition of a read comparison."""

    if initialized is None:
        return "not_observed"
    return "initialized" if initialized else "uninitialized_observed"


WRITE_COVER_GROUP = CoverGroupDef(
    "write_commit",
    (
        CoverPointDef(
            "write_activity",
            _values(*WRITE_ACTIVITY_LABELS),
            description=(
                "C-WRITE-SINGLE C-WRITE-MULTI C-WRITE-OR C-WRITE-HOLD"
            ),
        ),
        CoverPointDef(
            "write_payload_class",
            {
                **_values("zero", "all_ones", "alternating", "other"),
                **_ignored("idle"),
            },
            description="C-WRITE-SINGLE C-WRITE-OR",
        ),
    ),
    description=(
        "G-WRITE | checkpoints: C-WRITE-SINGLE C-WRITE-MULTI C-WRITE-OR "
        "C-WRITE-HOLD | scenarios: S-WRITE-SINGLE S-WRITE-MULTI S-WRITE-OR "
        "S-WRITE-HOLD"
    ),
)

READ_COVER_GROUP = CoverGroupDef(
    "read_port",
    (
        CoverPointDef(
            "read_port_count",
            _values(*READ_PORT_COUNT_LABELS),
            description="C-READ-PORTS",
        ),
        CoverPointDef(
            "read_write_relation",
            _values(*READ_WRITE_RELATION_LABELS),
            description="C-READ-WRITE-SAME C-READ-WRITE-DIFF C-READ-FOLLOW",
        ),
        CoverPointDef(
            "read_addr_sequence",
            _values(*READ_ADDR_SEQUENCE_LABELS),
            description="C-READ-LATENCY C-READ-STREAM C-READ-FOLLOW",
        ),
    ),
    description=(
        "G-READ | checkpoints: C-READ-LATENCY C-READ-PORTS C-READ-STREAM "
        "C-READ-WRITE-SAME C-READ-WRITE-DIFF C-READ-FOLLOW | scenarios: "
        "S-READ-LATENCY S-READ-PORTS S-READ-STREAM S-READ-WRITE-SAME "
        "S-READ-WRITE-DIFF S-READ-FOLLOW"
    ),
)

DEBUG_COVER_GROUP = CoverGroupDef(
    "debug_snapshot",
    (
        CoverPointDef(
            "debug_write_scope",
            {
                **_values("single", "multi_distinct", "multi_same_or"),
                **_ignored("idle"),
            },
            description="C-DEBUG-SNAPSHOT",
        ),
        CoverPointDef(
            "debug_index_coverage",
            {
                "all_initialized_indices": Bin.values("all_initialized_indices"),
                "partial_indices": Bin.ignore(Bin.values("partial_indices")),
            },
            description="C-DEBUG-SNAPSHOT C-ENV-INIT",
        ),
    ),
    description=(
        "G-DEBUG | checkpoints: C-DEBUG-SNAPSHOT | scenarios: S-DEBUG-SNAPSHOT"
    ),
)

BOUNDARY_COVER_GROUP = CoverGroupDef(
    "address_boundary",
    (
        CoverPointDef(
            "address_class",
            _values(*ADDRESS_CLASS_LABELS),
            description="C-ADDR-BOUNDARY",
        ),
    ),
    description=(
        "G-BOUNDARY | checkpoints: C-ADDR-BOUNDARY | scenarios: S-ADDR-BOUNDARY"
    ),
)

RECOVERY_COVER_GROUP = CoverGroupDef(
    "recovery_hold",
    (
        CoverPointDef(
            "hold_span",
            {
                "single_idle": Bin.values("single_idle"),
                "two_plus_idle": Bin.values("two_plus_idle"),
                "no_idle": Bin.ignore(Bin.values("no_idle")),
            },
            description="C-NO-RESET",
        ),
        CoverPointDef(
            "read_init_state",
            {
                "initialized": Bin.values("initialized"),
                "uninitialized_observed": Bin.ignore(
                    Bin.values("uninitialized_observed")
                ),
                "not_observed": Bin.ignore(Bin.values("not_observed")),
            },
            description="C-ENV-INIT C-INIT-UNDEFINED",
        ),
    ),
    description=(
        "G-RECOVERY | checkpoints: C-NO-RESET C-ENV-INIT C-INIT-UNDEFINED | "
        "scenarios: S-NO-RESET S-ENV-INIT S-INIT-UNDEFINED"
    ),
)

COVER_GROUPS = (
    WRITE_COVER_GROUP,
    READ_COVER_GROUP,
    DEBUG_COVER_GROUP,
    BOUNDARY_COVER_GROUP,
    RECOVERY_COVER_GROUP,
)
FUNCTIONAL_COVER_GROUPS = COVER_GROUPS
GROUPS = COVER_GROUPS

SELFTEST_COVER_GROUP = CoverGroupDef(
    "selftest_classification",
    (
        CoverPointDef(
            "write_activity",
            _values(*WRITE_ACTIVITY_LABELS),
            description="SELFTEST: write activity classifier",
        ),
        CoverPointDef(
            "read_write_relation",
            _values(*READ_WRITE_RELATION_LABELS),
            description="SELFTEST: read/write relation classifier",
        ),
        CoverPointDef(
            "address_class",
            _values(*ADDRESS_CLASS_LABELS),
            description="SELFTEST: address boundary classifier",
        ),
    ),
    description="SELFTEST: auxiliary classifier consistency, not DUT functional credit",
)


BEHAVIOR_GROUPS = {
    "G-WRITE": {
        "definition": WRITE_COVER_GROUP,
        "requirements": (
            "R-WRITE-SINGLE",
            "R-WRITE-MULTI",
            "R-WRITE-OR",
            "R-WRITE-HOLD",
        ),
        "checkpoints": (
            "C-WRITE-SINGLE",
            "C-WRITE-MULTI",
            "C-WRITE-OR",
            "C-WRITE-HOLD",
        ),
    },
    "G-READ": {
        "definition": READ_COVER_GROUP,
        "requirements": (
            "R-READ-LATENCY",
            "R-READ-PORTS",
            "R-READ-STREAM",
            "R-READ-WRITE-SAME",
            "R-READ-WRITE-DIFF",
            "R-READ-FOLLOW",
        ),
        "checkpoints": (
            "C-READ-LATENCY",
            "C-READ-PORTS",
            "C-READ-STREAM",
            "C-READ-WRITE-SAME",
            "C-READ-WRITE-DIFF",
            "C-READ-FOLLOW",
        ),
    },
    "G-DEBUG": {
        "definition": DEBUG_COVER_GROUP,
        "requirements": ("R-DEBUG-SNAPSHOT",),
        "checkpoints": ("C-DEBUG-SNAPSHOT",),
    },
    "G-BOUNDARY": {
        "definition": BOUNDARY_COVER_GROUP,
        "requirements": ("R-ADDR-BOUNDARY",),
        "checkpoints": ("C-ADDR-BOUNDARY",),
    },
    "G-RECOVERY": {
        "definition": RECOVERY_COVER_GROUP,
        "requirements": (
            "R-NO-RESET",
            "R-ENV-INIT",
            "R-INIT-UNDEFINED",
        ),
        "checkpoints": (
            "C-NO-RESET",
            "C-ENV-INIT",
            "C-INIT-UNDEFINED",
        ),
    },
}

REQUIREMENT_TO_CHECKPOINTS = {
    "R-WRITE-SINGLE": ("C-WRITE-SINGLE",),
    "R-WRITE-MULTI": ("C-WRITE-MULTI",),
    "R-WRITE-OR": ("C-WRITE-OR",),
    "R-WRITE-HOLD": ("C-WRITE-HOLD",),
    "R-READ-LATENCY": ("C-READ-LATENCY",),
    "R-READ-PORTS": ("C-READ-PORTS",),
    "R-READ-STREAM": ("C-READ-STREAM",),
    "R-READ-WRITE-SAME": ("C-READ-WRITE-SAME",),
    "R-READ-WRITE-DIFF": ("C-READ-WRITE-DIFF",),
    "R-READ-FOLLOW": ("C-READ-FOLLOW",),
    "R-DEBUG-SNAPSHOT": ("C-DEBUG-SNAPSHOT",),
    "R-ADDR-BOUNDARY": ("C-ADDR-BOUNDARY",),
    "R-NO-RESET": ("C-NO-RESET",),
    "R-ENV-INIT": ("C-ENV-INIT",),
    "R-INIT-UNDEFINED": ("C-INIT-UNDEFINED",),
}

CHECKPOINT_TO_SCENARIOS = {
    "C-WRITE-SINGLE": ("S-WRITE-SINGLE",),
    "C-WRITE-MULTI": ("S-WRITE-MULTI",),
    "C-WRITE-OR": ("S-WRITE-OR", "S-OR-INTENT-RESIDUAL"),
    "C-WRITE-HOLD": ("S-WRITE-HOLD",),
    "C-READ-LATENCY": ("S-READ-LATENCY",),
    "C-READ-PORTS": ("S-READ-PORTS",),
    "C-READ-STREAM": ("S-READ-STREAM",),
    "C-READ-WRITE-SAME": ("S-READ-WRITE-SAME",),
    "C-READ-WRITE-DIFF": ("S-READ-WRITE-DIFF",),
    "C-READ-FOLLOW": ("S-READ-FOLLOW",),
    "C-DEBUG-SNAPSHOT": ("S-DEBUG-SNAPSHOT",),
    "C-ADDR-BOUNDARY": ("S-ADDR-BOUNDARY",),
    "C-NO-RESET": ("S-NO-RESET",),
    "C-ENV-INIT": ("S-ENV-INIT",),
    "C-INIT-UNDEFINED": ("S-INIT-UNDEFINED",),
}

CHECKPOINT_SAMPLING = {
    "C-WRITE-SINGLE": (
        "write_commit",
        ("write_activity", "write_payload_class"),
        ("single_port", "zero", "all_ones", "alternating", "other"),
        "sample_write",
    ),
    "C-WRITE-MULTI": (
        "write_commit",
        ("write_activity",),
        ("multi_distinct_addr",),
        "sample_write",
    ),
    "C-WRITE-OR": (
        "write_commit",
        ("write_activity", "write_payload_class"),
        ("multi_same_addr",),
        "sample_write",
    ),
    "C-WRITE-HOLD": (
        "write_commit",
        ("write_activity",),
        ("idle_all_wen0",),
        "sample_write",
    ),
    "C-READ-LATENCY": (
        "read_port",
        ("read_addr_sequence",),
        ("first_capture",),
        "sample_read",
    ),
    "C-READ-PORTS": (
        "read_port",
        ("read_port_count",),
        ("none", "single", "subset", "all_14"),
        "sample_read",
    ),
    "C-READ-STREAM": (
        "read_port",
        ("read_addr_sequence",),
        ("new_address",),
        "sample_read",
    ),
    "C-READ-WRITE-SAME": (
        "read_port",
        ("read_write_relation",),
        ("single_same", "multi_same"),
        "sample_read",
    ),
    "C-READ-WRITE-DIFF": (
        "read_port",
        ("read_write_relation",),
        ("different",),
        "sample_read",
    ),
    "C-READ-FOLLOW": (
        "read_port",
        ("read_write_relation",),
        ("hold_follow",),
        "sample_read",
    ),
    "C-DEBUG-SNAPSHOT": (
        "debug_snapshot",
        ("debug_write_scope", "debug_index_coverage"),
        ("single", "multi_distinct", "multi_same_or", "all_initialized_indices"),
        "sample_debug",
    ),
    "C-ADDR-BOUNDARY": (
        "address_boundary",
        ("address_class",),
        (
            "lower_0x00",
            "upper_0x7f",
            "adjacent_0x01",
            "adjacent_0x7e",
            "interior_0x02_to_0x7d",
        ),
        "sample_boundary",
    ),
    "C-NO-RESET": (
        "recovery_hold",
        ("hold_span",),
        ("single_idle", "two_plus_idle"),
        "sample_recovery",
    ),
    "C-ENV-INIT": (
        "recovery_hold",
        ("read_init_state",),
        ("initialized",),
        "sample_recovery",
    ),
    "C-INIT-UNDEFINED": (
        "recovery_hold",
        ("read_init_state",),
        ("uninitialized_observed",),
        "sample_recovery",
    ),
}

SCENARIO_STATUS = {
    "S-WRITE-SINGLE": "active",
    "S-WRITE-MULTI": "active",
    "S-WRITE-OR": "active",
    "S-OR-INTENT-RESIDUAL": "out-of-domain",
    "S-WRITE-HOLD": "active",
    "S-READ-LATENCY": "active",
    "S-READ-PORTS": "active",
    "S-READ-STREAM": "active",
    "S-READ-WRITE-SAME": "active",
    "S-READ-WRITE-DIFF": "active",
    "S-READ-FOLLOW": "active",
    "S-DEBUG-SNAPSHOT": "active",
    "S-ADDR-BOUNDARY": "active",
    "S-NO-RESET": "active",
    "S-ENV-INIT": "active",
    "S-INIT-UNDEFINED": "deferred",
}


SAMPLING_CONTRACT = {
    "write_commit": {
        "phase": (
            "clock posedge: wen/addr/data captured on the committing rising edge, "
            "sampled after DUT.Step(1)"
        ),
        "valid": (
            "legal 7-bit addresses, 128-bit data, inputs stable before the rising "
            "edge; compare against ORACLE-MEM/ORACLE-OR before sampling"
        ),
        "comparison": (
            "testbench independent oracle on read port or debug snapshot; "
            "sample_write requires compared=True"
        ),
    },
    "read_port": {
        "phase": (
            "clock posedge: read address captured on this edge; compare outputs "
            "at the next stable point after DUT.Step(1)"
        ),
        "valid": (
            "compared read addresses were initialized first; no read valid/ready "
            "handshake exists"
        ),
        "comparison": (
            "testbench independent oracle ORACLE-READ per port; "
            "sample_read requires compared=True"
        ),
    },
    "debug_snapshot": {
        "phase": (
            "clock posedge: snapshot is combinational after write commit; sample "
            "after DUT.Step(1) and settle"
        ),
        "valid": (
            "only indices with a prior write history are compared; uninitialized "
            "indices are recorded, not judged"
        ),
        "comparison": (
            "testbench independent oracle ORACLE-DEBUG on initialized indices; "
            "sample_debug requires compared=True"
        ),
    },
    "address_boundary": {
        "phase": "clock posedge: boundary address write commit, sampled after DUT.Step(1)",
        "valid": "7-bit addresses 0x00, 0x01, 0x7e, 0x7f and interior addresses are legal",
        "comparison": (
            "testbench independent oracle on readback and snapshot, including "
            "adjacent-address alias checks; sample_boundary requires compared=True"
        ),
    },
    "recovery_hold": {
        "phase": (
            "clock posedge: consecutive all-wen=0 idle edges followed by a stable "
            "readback; no reset port exists"
        ),
        "valid": (
            "compared address was initialized before the idle window; "
            "uninitialized reads remain deferred and non-scoring"
        ),
        "comparison": (
            "testbench independent oracle ORACLE-MEM confirms the held value; "
            "sample_recovery requires compared=True"
        ),
    },
}

COVERAGE_RATIONALE = {
    "goals": (
        "default 100% goal on every formal group and point, matching the "
        "COV-WRITE/READ/DEBUG/ADDR/NO-RESET/ENV-INIT targets; no handshake bins "
        "are invented for an interface that has none"
    ),
    "weights": "all points and bins keep the default weight 1; nothing is down-weighted",
    "ignore": {
        "write_payload_class.idle": (
            "no enabled write carries no payload; idle writes are covered by "
            "write_activity.idle_all_wen0"
        ),
        "debug_write_scope.idle": "snapshot scope is sampled only for write commits",
        "debug_index_coverage.partial_indices": (
            "intermediate debug reads are diagnostic only; the completion "
            "obligation requires all initialized indices to be compared"
        ),
        "hold_span.no_idle": (
            "zero idle edges is a write commit, covered by G-WRITE; C-NO-RESET "
            "requires one and at least two idle edges"
        ),
        "read_init_state.uninitialized_observed": (
            "R-INIT-UNDEFINED is open/deferred; the observation is recorded but "
            "must not count as a numeric pass"
        ),
        "read_init_state.not_observed": (
            "recovery samples without a read observation do not assert an "
            "initialization precondition"
        ),
    },
    "crosses": {
        "write_activity": (
            "concurrency x address relation is encoded in one point: single, "
            "multi_distinct, multi_same (OR), and idle; the same-address OR "
            "cross is the distinguishing S-WRITE-OR observation"
        ),
        "read_write_relation": (
            "same-edge write hit x read capture relation is encoded in one point: "
            "idle, single_same, multi_same, different, hold_follow; this covers "
            "S-READ-WRITE-SAME/DIFF/FOLLOW without an explosion of auto-cross bins"
        ),
    },
}


def verify_traceability() -> None:
    """Assert that groups, requirements, checkpoints and scenarios agree.

    This is an account consistency check over the design/verification specs.  It
    proves only that the declared IDs are linked; it does not prove an oracle or
    that any observation was compared.
    """

    requirement_groups = {}
    for group_id, record in BEHAVIOR_GROUPS.items():
        definition = record["definition"]
        if not isinstance(definition, CoverGroupDef):
            raise AssertionError(f"{group_id}: missing CoverGroupDef")
        if not definition.points:
            raise AssertionError(f"{group_id}: cover group has no points")
        for point in definition.points:
            if not point.description:
                raise AssertionError(
                    f"{group_id}: point {point.name} lacks checkpoint traceability"
                )
        for requirement in record["requirements"]:
            if requirement in requirement_groups:
                raise AssertionError(f"{requirement}: assigned to multiple groups")
            requirement_groups[requirement] = group_id
        checkpoint_text = " ".join(definition.description.split())
        for checkpoint in record["checkpoints"]:
            if checkpoint not in checkpoint_text:
                raise AssertionError(
                    f"{group_id}: checkpoint {checkpoint} missing from description"
                )

    if set(requirement_groups) != set(REQUIREMENT_TO_CHECKPOINTS):
        missing = sorted(set(REQUIREMENT_TO_CHECKPOINTS) - set(requirement_groups))
        extra = sorted(set(requirement_groups) - set(REQUIREMENT_TO_CHECKPOINTS))
        raise AssertionError(
            f"requirement mapping mismatch missing={missing} extra={extra}"
        )

    known_checkpoints = set()
    for requirement, checkpoints in REQUIREMENT_TO_CHECKPOINTS.items():
        if not checkpoints:
            raise AssertionError(f"{requirement}: no checkpoint")
        known_checkpoints.update(checkpoints)
    if known_checkpoints != set(CHECKPOINT_TO_SCENARIOS):
        raise AssertionError("checkpoint/scenario table does not cover all checkpoints")

    for checkpoint, scenarios in CHECKPOINT_TO_SCENARIOS.items():
        if not scenarios:
            raise AssertionError(f"{checkpoint}: no scenario")
        for scenario in scenarios:
            if scenario not in SCENARIO_STATUS:
                raise AssertionError(
                    f"{checkpoint}: unknown scenario {scenario}"
                )
            if SCENARIO_STATUS[scenario] not in (
                "active",
                "deferred",
                "out-of-domain",
            ):
                raise AssertionError(
                    f"{scenario}: invalid status {SCENARIO_STATUS[scenario]}"
                )
    if "active" not in SCENARIO_STATUS.values():
        raise AssertionError("no active scenario")

    group_names = {group.name for group in COVER_GROUPS}
    if set(SAMPLING_CONTRACT) != group_names:
        raise AssertionError(
            "sampling contract table does not match formal coverage groups"
        )
    for group_name, contract in SAMPLING_CONTRACT.items():
        for field in ("phase", "valid", "comparison"):
            if not contract.get(field):
                raise AssertionError(
                    f"{group_name}: sampling contract lacks {field}"
                )
    for field in ("goals", "weights", "ignore", "crosses"):
        if not COVERAGE_RATIONALE.get(field):
            raise AssertionError(f"coverage rationale lacks {field}")

    point_bins = {}
    for definition in COVER_GROUPS:
        for point in definition.points:
            for bin_name in point.bins:
                point_bins[(point.name, bin_name)] = definition.name
    for reference, reason in COVERAGE_RATIONALE["ignore"].items():
        point_name, bin_name = reference.rsplit(".", 1)
        if (point_name, bin_name) not in point_bins:
            raise AssertionError(f"ignore rationale references unknown bin {reference}")
        if not reason:
            raise AssertionError(f"ignore rationale for {reference} is empty")

    if set(CHECKPOINT_SAMPLING) != set(CHECKPOINT_TO_SCENARIOS):
        raise AssertionError(
            "checkpoint sampling table does not cover all checkpoints"
        )
    definitions_by_name = {
        record["definition"].name: record["definition"]
        for record in BEHAVIOR_GROUPS.values()
    }
    for checkpoint, (group_name, point_names, bins, entry) in (
        CHECKPOINT_SAMPLING.items()
    ):
        definition = definitions_by_name.get(group_name)
        if definition is None:
            raise AssertionError(
                f"{checkpoint}: unknown coverage group {group_name}"
            )
        points = {point.name: point for point in definition.points}
        for point_name in point_names:
            if point_name not in points:
                raise AssertionError(
                    f"{checkpoint}: group {group_name} lacks point {point_name}"
                )
        for bin_name in bins:
            if not any(bin_name in points[name].bins for name in point_names):
                raise AssertionError(
                    f"{checkpoint}: none of {point_names} defines bin {bin_name}"
                )
        if not callable(getattr(FunctionalCoverage, entry, None)):
            raise AssertionError(
                f"{checkpoint}: sampling entry {entry} is missing"
            )


class FunctionalCoverage:
    """Instantiate the formal groups and sample compared observations."""

    def __init__(self) -> None:
        self.write = WRITE_COVER_GROUP.instantiate("VfRegFile.G-WRITE.commit")
        self.read = READ_COVER_GROUP.instantiate("VfRegFile.G-READ.port")
        self.debug = DEBUG_COVER_GROUP.instantiate("VfRegFile.G-DEBUG.snapshot")
        self.boundary = BOUNDARY_COVER_GROUP.instantiate(
            "VfRegFile.G-BOUNDARY.address"
        )
        self.recovery = RECOVERY_COVER_GROUP.instantiate(
            "VfRegFile.G-RECOVERY.hold"
        )

    @property
    def groups(self):
        return (self.write, self.read, self.debug, self.boundary, self.recovery)

    @staticmethod
    def _require_compared(compared: bool) -> None:
        if compared is not True:
            raise ValueError(
                "functional coverage only records observations that were compared"
            )

    def sample_write(self, *, wen_mask, addrs, datas, compared: bool):
        self._require_compared(compared)
        return self.write.sample(
            {
                "write_activity": classify_write_activity(wen_mask, addrs),
                "write_payload_class": classify_write_payload(wen_mask, datas),
            }
        )

    def sample_read(
        self,
        *,
        port_count,
        write_wen_mask,
        write_addrs,
        read_addrs,
        previous_read_addrs,
        captured_mask,
        compared: bool,
    ):
        self._require_compared(compared)
        return self.read.sample(
            {
                "read_port_count": classify_read_port_count(port_count),
                "read_write_relation": classify_read_write_relation(
                    write_wen_mask, write_addrs, read_addrs, captured_mask
                ),
                "read_addr_sequence": classify_read_addr_sequence(
                    read_addrs, previous_read_addrs
                ),
            }
        )

    def sample_debug(self, *, write_activity, all_initialized, compared: bool):
        self._require_compared(compared)
        return self.debug.sample(
            {
                "debug_write_scope": classify_debug_write_scope(write_activity),
                "debug_index_coverage": classify_debug_index_coverage(
                    all_initialized
                ),
            }
        )

    def sample_boundary(self, *, addresses, compared: bool):
        self._require_compared(compared)
        samples = []
        for address in addresses:
            samples.append(
                self.boundary.sample({"address_class": classify_address(address)})
            )
        return samples

    def sample_recovery(
        self,
        *,
        idle_cycles,
        read_initialized=None,
        compared: bool,
    ):
        self._require_compared(compared)
        return self.recovery.sample(
            {
                "hold_span": classify_hold_span(idle_cycles),
                "read_init_state": classify_read_init_state(read_initialized),
            }
        )


def run_selftest() -> dict:
    """Run the capture=False classifier self-check and return its report."""

    verify_traceability()
    group = SELFTEST_COVER_GROUP.instantiate(
        "VfRegFile.SELFTEST.classification", capture=False
    )

    write_vectors = (
        (0, [0] * WRITE_PORTS, "idle_all_wen0"),
        (0b0000001, [0x00] + [0] * 6, "single_port"),
        (0b0000011, [0x10, 0x11] + [0] * 5, "multi_distinct_addr"),
        (0b0000011, [0x20, 0x20] + [0] * 5, "multi_same_addr"),
    )
    relation_vectors = (
        (0, [0] * WRITE_PORTS, [0] * READ_PORTS, 0, "idle"),
        (0b1, [0x00] + [0] * 6, [0x00] * READ_PORTS, 0b1, "single_same"),
        (
            0b11,
            [0x7F] * 2 + [0] * 5,
            [0x7F] * READ_PORTS,
            0b1,
            "multi_same",
        ),
        (0b1, [0x01] + [0] * 6, [0x00] * READ_PORTS, 0b1, "different"),
        (0b1, [0x40] + [0] * 6, [0x40] * READ_PORTS, 0, "hold_follow"),
    )
    address_vectors = (
        (0x00, "lower_0x00"),
        (0x7F, "upper_0x7f"),
        (0x01, "adjacent_0x01"),
        (0x7E, "adjacent_0x7e"),
        (0x40, "interior_0x02_to_0x7d"),
    )

    count = max(len(write_vectors), len(relation_vectors), len(address_vectors))
    for index in range(count):
        wen_mask, addrs, write_label = write_vectors[index % len(write_vectors)]
        (
            rel_wen,
            rel_write_addrs,
            rel_read_addrs,
            captured_mask,
            relation_label,
        ) = relation_vectors[index % len(relation_vectors)]
        address, address_label = address_vectors[index % len(address_vectors)]
        sample = group.sample(
            {
                "write_activity": classify_write_activity(wen_mask, addrs),
                "read_write_relation": classify_read_write_relation(
                    rel_wen, rel_write_addrs, rel_read_addrs, captured_mask
                ),
                "address_class": classify_address(address),
            }
        )
        expected = {
            "write_activity": write_label,
            "read_write_relation": relation_label,
            "address_class": address_label,
        }
        for point, label in expected.items():
            bins = sample.point_bins[point]
            if bins != (label,):
                raise AssertionError(
                    f"selftest sampling mismatch for {point}: {bins} != {(label,)}"
                )

    report = group.report()
    if report["sampling_backend"] != "manual":
        raise AssertionError(
            f"selftest expected manual sampling, got {report['sampling_backend']}"
        )
    if report["samples"] != count:
        raise AssertionError(
            f"selftest sample count mismatch: {report['samples']} != {count}"
        )
    if not report["goal_met"] or report["coverage"] != 100.0:
        raise AssertionError(
            f"selftest coverage is {report['coverage']} goal_met={report['goal_met']}"
        )
    return report
