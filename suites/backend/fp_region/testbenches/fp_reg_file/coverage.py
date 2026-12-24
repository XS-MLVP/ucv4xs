"""Functional coverage model for the FpRegFile unit-test project.

The groups below mirror the accepted behaviour families in
``docs/spec/design/FpRegFile.md`` (``G-PORT``, ``G-WRITE``, ``G-READ``,
``G-MERGE``, ``G-RW``, ``G-DEBUG``, ``G-INIT``) and the coverage goals
``COV-WRITE-BASIC``, ``COV-READ-BASIC``, ``COV-MERGE``, ``COV-RW``,
``COV-DEBUG``, ``COV-INIT`` and ``COV-BOUNDARY`` from
``docs/spec/verification/FpRegFile.md``.

Every ``CoverPointDef`` carries the checkpoint ID it observes in its
``description`` so a batch review can line up the coverage point with the
accepted cheap check in the design spec.  The observed fields are the real
FpRegFile ports (8-bit address, 64-bit data, 14 read ports, 7 write ports and
256 debug outputs); nothing here is derived from RTL internals.

This module only *defines* the observation model.  Actual sampling that proves
an observation occurred is added in the coverage-point implementation
substage; a bin hit alone is never treated as a functional PASS.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

DATA_ALL_ZERO = 0x0000000000000000
DATA_ALL_ONES = 0xFFFFFFFFFFFFFFFF
DATA_ALT_A = 0xAAAAAAAAAAAAAAAA
DATA_ALT_5 = 0x5555555555555555
DATA_BIT0 = 0x0000000000000001
DATA_BIT63 = 0x8000000000000000

READ_PORTS = tuple(range(14))
WRITE_PORTS = tuple(range(7))


def _write_port_bins():
    return {f"port_{p}": Bin.values(p) for p in WRITE_PORTS}


def _read_port_bins():
    return {f"port_{n}": Bin.values(n) for n in READ_PORTS}


# G-PORT / COV-BOUNDARY: port set, same-cycle parallelism and static scope.
# Checkpoints C-PORT-01, C-PORT-02, C-PORT-03, C-MEM-01, C-INPUT-01.
PORT_GROUP = CoverGroupDef(
    "FpRegFile.port",
    (
        CoverPointDef(
            "port_parallel",
            {
                "all_14_read_7_write_256_debug": Bin.values("full"),
                "partial": Bin.values("partial"),
                "none": Bin.values("none"),
            },
            description="C-PORT-02 / S-PORT-PARALLEL: 14 reads, 7 writes and 256 debug outputs active in one cycle",
        ),
        CoverPointDef(
            "port_scope",
            {
                "no_control_ports": Bin.values("no_control_ports"),
            },
            description="C-PORT-03 / S-PORT-SCOPE: no reset/valid/ready/flush/error port in the accepted IO contract",
        ),
        CoverPointDef(
            "address_boundary",
            {
                "addr_0": Bin.values(0),
                "addr_255": Bin.values(255),
                "addr_mid": Bin.values(128),
            },
            description="C-MEM-01 / COV-BOUNDARY: address 0, 255 and a middle index are all legal",
        ),
        CoverPointDef(
            "mem_index_class",
            {
                "low": Bin.values("low"),
                "middle": Bin.values("middle"),
                "high": Bin.values("high"),
            },
            description="C-MEM-01 / S-MEM-SWEEP: 256x64 storage index range exercised",
        ),
    ),
)


# G-PORT / S-INPUT-STABLE: legal input domain and producer-side rejection.
# Checkpoint C-INPUT-01.  A rejected out-of-range offer never reaches the DUT
# sampling edge, so it is sampled from the producer contract path instead of a
# clock cycle.
INPUT_GROUP = CoverGroupDef(
    "FpRegFile.input",
    (
        CoverPointDef(
            "input_legal_domain",
            {
                "addr_in_range": Bin.values("addr_in_range"),
                "addr_out_of_range": Bin.values("addr_out_of_range"),
                "wen_zero_no_write": Bin.values("wen_zero_no_write"),
            },
            description="C-INPUT-01 / S-INPUT-STABLE: wen/addr/data and read address legal before the sampling edge; illegal offers are rejected by the producer contract",
        ),
    ),
)


# G-WRITE / COV-WRITE-BASIC: single-port accept, decode and persistence.
# Checkpoints C-WRITE-01, C-WRITE-02.
WRITE_GROUP = CoverGroupDef(
    "FpRegFile.write",
    (
        CoverPointDef(
            "write_port",
            _write_port_bins(),
            description="C-WRITE-01 / S-WRITE-SINGLE: each of the 7 write ports commits at least once",
        ),
        CoverPointDef(
            "write_data_class",
            {
                "all_zero": Bin.values("all_zero"),
                "all_ones": Bin.values("all_ones"),
                "alt_a": Bin.values("alt_a"),
                "alt_5": Bin.values("alt_5"),
                "bit0": Bin.values("bit0"),
                "bit63": Bin.values("bit63"),
                "random": Bin.values("random"),
            },
            description="C-WRITE-01 / COV-BOUNDARY: 64-bit data equivalence classes including OR identity and absorber",
        ),
        CoverPointDef(
            "write_addr_class",
            {
                "addr_0": Bin.values("addr_0"),
                "addr_255": Bin.values("addr_255"),
                "addr_mid": Bin.values("addr_mid"),
            },
            description="C-WRITE-01 / COV-BOUNDARY: write decode at address boundaries and middle index",
        ),
        CoverPointDef(
            "write_accept",
            {
                "wen_one_commit": Bin.values("wen_one_commit"),
                "wen_zero_noop": Bin.values("wen_zero_noop"),
                "write_a_keeps_b": Bin.values("write_a_keeps_b"),
            },
            description="C-WRITE-01 / S-WRITE-SINGLE: wen=1 commits, wen=0 is a no-op, writing A leaves B unchanged",
        ),
        CoverPointDef(
            "persist_cycles",
            {
                "cycle_0": Bin.values(0),
                "cycle_1": Bin.values(1),
                "cycle_2": Bin.values(2),
                "cycle_3_plus": Bin.values(3),
            },
            description="C-WRITE-02 / S-WRITE-PERSIST: committed value held for at least 3 cycles without a same-address write",
        ),
    ),
)


# G-READ / COV-READ-BASIC: unconditional address latch and combinational select.
# Checkpoints C-READ-01, C-READ-02, C-READ-03.
READ_GROUP = CoverGroupDef(
    "FpRegFile.read",
    (
        CoverPointDef(
            "read_port",
            _read_port_bins(),
            description="C-READ-01 / S-READ-LATCH: each of the 14 read ports latches an address at least once",
        ),
        CoverPointDef(
            "read_addr_class",
            {
                "addr_0": Bin.values("addr_0"),
                "addr_255": Bin.values("addr_255"),
                "addr_mid": Bin.values("addr_mid"),
            },
            description="C-READ-02 / COV-BOUNDARY: read address 0/255/middle all select the matching storage item",
        ),
        CoverPointDef(
            "read_data_class",
            {
                "all_zero": Bin.values("all_zero"),
                "all_ones": Bin.values("all_ones"),
                "alt_a": Bin.values("alt_a"),
                "alt_5": Bin.values("alt_5"),
            },
            description="C-READ-02 / COV-BOUNDARY: full 64-bit read data classes, no width truncation",
        ),
        CoverPointDef(
            "read_latch_change",
            {
                "address_changed": Bin.values("address_changed"),
                "address_held": Bin.values("address_held"),
            },
            description="C-READ-01 / S-READ-LATCH: address change is latched without any read enable",
        ),
        CoverPointDef(
            "read_follow",
            {
                "stable_no_write": Bin.values("stable_no_write"),
                "same_addr_write_follows": Bin.values("same_addr_write_follows"),
                "offaddr_write_keeps": Bin.values("offaddr_write_keeps"),
            },
            description="C-READ-03 / S-READ-FOLLOW: read data follows a same-address write and ignores an off-address write",
        ),
    ),
)


# G-MERGE / COV-MERGE: same-cycle same-address bitwise-OR merge.
# Checkpoint C-MERGE-01.  C-MERGE-02 stays open and is not binned as a PASS.
MERGE_GROUP = CoverGroupDef(
    "FpRegFile.merge",
    (
        CoverPointDef(
            "merge_width",
            {
                "ports_1": Bin.values(1),
                "ports_2": Bin.values(2),
                "ports_3": Bin.values(3),
                "ports_7": Bin.values(7),
            },
            description="C-MERGE-01 / S-MERGE-OR, S-MERGE-ZERO: same-address 2/3/7-port OR merges plus the single-port zero-clear boundary",
        ),
        CoverPointDef(
            "merge_data_pattern",
            {
                "all_zero": Bin.values("all_zero"),
                "all_ones": Bin.values("all_ones"),
                "alt_a": Bin.values("alt_a"),
                "alt_5": Bin.values("alt_5"),
                "complementary": Bin.values("complementary"),
                "random": Bin.values("random"),
            },
            description="C-MERGE-01 / S-MERGE-OR: OR result distinguishable from last-writer-wins and fixed-port-priority across declared data classes",
        ),
    ),
)


# Zero handling is only meaningful when at least one hit port supplies zero, so
# it is a separate group sampled only for those events.  Checkpoint C-MERGE-01.
MERGE_ZERO_GROUP = CoverGroupDef(
    "FpRegFile.merge_zero",
    (
        CoverPointDef(
            "merge_zero",
            {
                "single_port_zero_clears": Bin.values("single_port_zero_clears"),
                "multi_port_zero_keeps_ones": Bin.values("multi_port_zero_keeps_ones"),
            },
            description="C-MERGE-01 / S-MERGE-ZERO: OR identity and absorber boundary for zero data",
        ),
    ),
)


# G-RW / COV-RW: same-cycle read/write visibility.
# Checkpoint C-RW-01.
RW_GROUP = CoverGroupDef(
    "FpRegFile.rw",
    (
        CoverPointDef(
            "rw_relation",
            {
                "same_addr_this_cycle": Bin.values("same_addr_this_cycle"),
                "prelatched_same_addr": Bin.values("prelatched_same_addr"),
                "offaddr": Bin.values("offaddr"),
            },
            description="C-RW-01 / S-RW-SAME, S-RW-PRELATCH, S-RW-OFFADDR: same-address and off-address read/write relations",
        ),
        CoverPointDef(
            "rw_phase",
            {
                "pre_edge_old": Bin.values("pre_edge_old"),
                "post_edge_new": Bin.values("post_edge_new"),
            },
            description="C-RW-01 / S-RW-SAME: pre-edge old value and post-edge new value sampled in the same cycle",
        ),
    ),
)


# G-DEBUG / COV-DEBUG: 256-entry combinational bypass mirror.
# Checkpoint C-DEBUG-01.
DEBUG_GROUP = CoverGroupDef(
    "FpRegFile.debug",
    (
        CoverPointDef(
            "debug_index_class",
            {
                "index_0": Bin.values(0),
                "index_255": Bin.values(255),
                "index_random": Bin.values("index_random"),
            },
            description="C-DEBUG-01 / S-DEBUG-MIRROR: debug index 0, 255 and a deterministic random index",
        ),
        CoverPointDef(
            "debug_visibility",
            {
                "same_step_after_write": Bin.values("same_step_after_write"),
                "unchanged_without_write": Bin.values("unchanged_without_write"),
            },
            description="C-DEBUG-01 / S-DEBUG-MIRROR: debug[K] mirrors mem[K] in the same time step as the write edge",
        ),
    ),
)


# G-INIT / COV-INIT: no reset port and no defined initial value.
# Checkpoint C-INIT-01.  C-INIT-02 / OPEN-INIT-01 stays open and is not binned.
INIT_GROUP = CoverGroupDef(
    "FpRegFile.init",
    (
        CoverPointDef(
            "init_prewrite",
            {
                "prewrite_unknown_not_compared": Bin.values("prewrite_unknown_not_compared"),
            },
            description="C-INIT-01 / S-INIT-NORESET: no reset port; pre-write values are excluded from comparison",
        ),
        CoverPointDef(
            "init_first_write",
            {
                "first_write_determined": Bin.values("first_write_determined"),
            },
            description="C-INIT-01 / S-INIT-NORESET: after a known write the target address is determined and matches the model",
        ),
    ),
)


FUNCTIONAL_GROUPS = {
    "port": PORT_GROUP,
    "input": INPUT_GROUP,
    "write": WRITE_GROUP,
    "read": READ_GROUP,
    "merge": MERGE_GROUP,
    "merge_zero": MERGE_ZERO_GROUP,
    "rw": RW_GROUP,
    "debug": DEBUG_GROUP,
    "init": INIT_GROUP,
}


# Traceability from every accepted checkpoint/scenario to the group and point
# that observes it.  Open items are listed explicitly with their blocker so the
# module never implies an unconfirmed requirement is covered.
CHECKPOINT_TRACEABILITY = {
    "C-PORT-01": ("FR-PORT-01", "S-PORT-MAP", "FpRegFile.port", ("port_scope", "port_parallel")),
    "C-PORT-02": ("FR-PORT-02", "S-PORT-PARALLEL", "FpRegFile.port", ("port_parallel",)),
    "C-PORT-03": ("FR-PORT-03", "S-PORT-SCOPE", "FpRegFile.port", ("port_scope",)),
    "C-MEM-01": ("FR-MEM-01", "S-MEM-SWEEP", "FpRegFile.port", ("mem_index_class", "address_boundary")),
    "C-INPUT-01": ("FR-INPUT-01", "S-INPUT-STABLE", (("FpRegFile.input", ("input_legal_domain",)),)),
    "C-WRITE-01": ("FR-WRITE-01", "S-WRITE-SINGLE", "FpRegFile.write", ("write_port", "write_data_class", "write_addr_class", "write_accept")),
    "C-WRITE-02": ("FR-WRITE-02", "S-WRITE-PERSIST", "FpRegFile.write", ("persist_cycles",)),
    "C-READ-01": ("FR-READ-01", "S-READ-LATCH", "FpRegFile.read", ("read_port", "read_latch_change")),
    "C-READ-02": ("FR-READ-02", "S-READ-DATA", "FpRegFile.read", ("read_addr_class", "read_data_class")),
    "C-READ-03": ("FR-READ-03", "S-READ-FOLLOW", "FpRegFile.read", ("read_follow",)),
    "C-MERGE-01": ("FR-MERGE-01", "S-MERGE-OR", (("FpRegFile.merge", ("merge_width", "merge_data_pattern")), ("FpRegFile.merge_zero", ("merge_zero",)))),
    "C-RW-01": ("FR-RW-01", "S-RW-SAME", "FpRegFile.rw", ("rw_relation", "rw_phase")),
    "C-DEBUG-01": ("FR-DEBUG-01", "S-DEBUG-MIRROR", "FpRegFile.debug", ("debug_index_class", "debug_visibility")),
    "C-INIT-01": ("FR-INIT-01", "S-INIT-NORESET", "FpRegFile.init", ("init_prewrite", "init_first_write")),
}

OPEN_CHECKPOINTS = {
    "C-MERGE-02": "FR-MERGE-02 / OPEN-MERGE-01: upper-level same-address concurrency contract not confirmed",
    "C-INIT-02": "FR-INIT-02 / OPEN-INIT-01: system initialisation policy not confirmed",
}


def checkpoint_ids():
    """Return the checkpoint IDs present in the coverage definitions."""
    return set(CHECKPOINT_TRACEABILITY) | set(OPEN_CHECKPOINTS)


def traceability_selfcheck():
    """Consistency check: groups, points and checkpoint IDs line up.

    This is an auxiliary, non-capturing self-check.  Passing it only proves the
    account is consistent; it says nothing about whether any DUT behaviour was
    actually observed or compared.
    """
    seen = {}
    for group_name, group in FUNCTIONAL_GROUPS.items():
        if group.name != group_name:
            raise AssertionError(f"group key {group_name!r} != declared name {group.name!r}")
        point_names = set()
        for point in group.points:
            if point.name in point_names:
                raise AssertionError(f"duplicate point {group_name}.{point.name}")
            point_names.add(point.name)
            if not point.bins:
                raise AssertionError(f"point {group_name}.{point.name} has no bins")
            if not point.description:
                raise AssertionError(f"point {group_name}.{point.name} has no description")
        seen[group_name] = point_names

    def _group_entries(group_spec, point_names):
        if isinstance(group_spec, str):
            return ((group_spec, point_names),)
        return tuple(group_spec)

    for checkpoint, (requirement, scenario, group_spec, point_names) in CHECKPOINT_TRACEABILITY.items():
        for group_name, names in _group_entries(group_spec, point_names):
            if group_name not in FUNCTIONAL_GROUPS:
                raise AssertionError(f"{checkpoint} references unknown group {group_name}")
            for point_name in names:
                if point_name not in seen[group_name]:
                    raise AssertionError(f"{checkpoint} references unknown point {group_name}.{point_name}")

    referenced = set()
    for _requirement, _scenario, group_spec, point_names in CHECKPOINT_TRACEABILITY.values():
        for group_name, names in _group_entries(group_spec, point_names):
            for point_name in names:
                referenced.add(f"{group_name}.{point_name}")
    for group_name, point_names in seen.items():
        for point_name in point_names:
            if f"{group_name}.{point_name}" not in referenced:
                raise AssertionError(f"point {group_name}.{point_name} is not traced to any checkpoint")

    return {
        "checkpoints": sorted(checkpoint_ids()),
        "groups": {name: sorted(points) for name, points in seen.items()},
        "open": dict(OPEN_CHECKPOINTS),
    }


# ---------------------------------------------------------------------------
# Checkpoint -> coverage-check -> sampling entry registry.
#
# A "coverage check" is the implemented observation for one accepted
# checkpoint: the group/points that receive the sample, the real DUT fields the
# snapshot is taken from, and the sampling phase.  Open checkpoints are listed
# with status "deferred" and no bin so they cannot be mistaken for PASS.
# ---------------------------------------------------------------------------
COVERAGE_CHECKS = {
    "C-PORT-01": {
        "requirement": "FR-PORT-01",
        "scenario": "S-PORT-MAP",
        "group": "FpRegFile.port",
        "points": ("port_scope", "port_parallel"),
        "observed_fields": ("clock", "io_readPorts_0..13_addr/data", "io_writePorts_0..6_wen/addr/data", "io_debug_all_rdata_0..255"),
        "sampling": "static_port_map + cycle_snapshot",
        "sampler": "sample_port_parallel",
        "status": "implemented",
    },
    "C-PORT-02": {
        "requirement": "FR-PORT-02",
        "scenario": "S-PORT-PARALLEL",
        "group": "FpRegFile.port",
        "points": ("port_parallel",),
        "observed_fields": ("io_readPorts_0..13_addr/data", "io_writePorts_0..6_wen/addr/data", "io_debug_all_rdata_0..255"),
        "sampling": "post_edge_cycle_snapshot",
        "sampler": "sample_port_parallel",
        "status": "implemented",
    },
    "C-PORT-03": {
        "requirement": "FR-PORT-03",
        "scenario": "S-PORT-SCOPE",
        "group": "FpRegFile.port",
        "points": ("port_scope",),
        "observed_fields": ("name/direction/width of exported ports",),
        "sampling": "static_port_map",
        "sampler": "sample_port_scope",
        "status": "implemented",
    },
    "C-MEM-01": {
        "requirement": "FR-MEM-01",
        "scenario": "S-MEM-SWEEP",
        "group": "FpRegFile.port",
        "points": ("mem_index_class", "address_boundary"),
        "observed_fields": ("io_debug_all_rdata_K", "io_readPorts_N_data"),
        "sampling": "post_edge_snapshot",
        "sampler": "sample_mem_index",
        "status": "implemented",
    },
    "C-INPUT-01": {
        "requirement": "FR-INPUT-01",
        "scenario": "S-INPUT-STABLE",
        "group": "FpRegFile.input",
        "points": ("input_legal_domain",),
        "observed_fields": ("io_writePorts_0..6_wen/addr/data", "io_readPorts_0..13_addr"),
        "sampling": "pre_edge_snapshot + producer_rejection",
        "sampler": "sample_input_domain",
        "status": "implemented",
    },
    "C-WRITE-01": {
        "requirement": "FR-WRITE-01",
        "scenario": "S-WRITE-SINGLE",
        "group": "FpRegFile.write",
        "points": ("write_port", "write_data_class", "write_addr_class", "write_accept"),
        "observed_fields": ("io_writePorts_0..6_wen/addr/data", "io_debug_all_rdata_A", "io_readPorts_N_data"),
        "sampling": "post_edge_snapshot",
        "sampler": "sample_write",
        "status": "implemented",
    },
    "C-WRITE-02": {
        "requirement": "FR-WRITE-02",
        "scenario": "S-WRITE-PERSIST",
        "group": "FpRegFile.write",
        "points": ("persist_cycles",),
        "observed_fields": ("io_readPorts_N_data", "io_debug_all_rdata_K"),
        "sampling": "multi_cycle_post_edge_snapshot",
        "sampler": "sample_persist",
        "status": "implemented",
    },
    "C-READ-01": {
        "requirement": "FR-READ-01",
        "scenario": "S-READ-LATCH",
        "group": "FpRegFile.read",
        "points": ("read_port", "read_latch_change"),
        "observed_fields": ("io_readPorts_0..13_addr/data",),
        "sampling": "post_edge_snapshot",
        "sampler": "sample_read",
        "status": "implemented",
    },
    "C-READ-02": {
        "requirement": "FR-READ-02",
        "scenario": "S-READ-DATA",
        "group": "FpRegFile.read",
        "points": ("read_addr_class", "read_data_class"),
        "observed_fields": ("io_readPorts_0..13_addr/data",),
        "sampling": "post_edge_snapshot",
        "sampler": "sample_read",
        "status": "implemented",
    },
    "C-READ-03": {
        "requirement": "FR-READ-03",
        "scenario": "S-READ-FOLLOW",
        "group": "FpRegFile.read",
        "points": ("read_follow",),
        "observed_fields": ("io_readPorts_N_data", "io_writePorts_0..6_wen/addr/data"),
        "sampling": "pre_post_edge_snapshot",
        "sampler": "sample_read_follow",
        "status": "implemented",
    },
    "C-MERGE-01": {
        "requirement": "FR-MERGE-01",
        "scenario": "S-MERGE-OR",
        "group": "FpRegFile.merge",
        "points": ("merge_width", "merge_data_pattern"),
        "groups": (
            ("FpRegFile.merge", ("merge_width", "merge_data_pattern")),
            ("FpRegFile.merge_zero", ("merge_zero",)),
        ),
        "observed_fields": ("io_writePorts_0..6_wen/addr/data", "io_debug_all_rdata_addr", "io_readPorts_N_data"),
        "sampling": "post_edge_snapshot",
        "sampler": "sample_merge",
        "status": "implemented",
    },
    "C-MERGE-02": {
        "requirement": "FR-MERGE-02",
        "scenario": "S-MERGE-UPPER",
        "group": "FpRegFile.merge",
        "points": (),
        "observed_fields": (),
        "sampling": "not_applicable",
        "sampler": "none",
        "status": "deferred",
        "reason": "OPEN-MERGE-01: upper-level same-address concurrency contract is unconfirmed; no independent expected, so no bin is sampled.",
    },
    "C-RW-01": {
        "requirement": "FR-RW-01",
        "scenario": "S-RW-SAME",
        "group": "FpRegFile.rw",
        "points": ("rw_relation", "rw_phase"),
        "observed_fields": ("io_writePorts_0..6_wen/addr/data", "io_readPorts_N_addr/data"),
        "sampling": "pre_post_edge_snapshot",
        "sampler": "sample_rw",
        "status": "implemented",
    },
    "C-DEBUG-01": {
        "requirement": "FR-DEBUG-01",
        "scenario": "S-DEBUG-MIRROR",
        "group": "FpRegFile.debug",
        "points": ("debug_index_class", "debug_visibility"),
        "observed_fields": ("io_debug_all_rdata_0..255", "io_writePorts_0..6_wen/addr/data"),
        "sampling": "combinational_snapshot",
        "sampler": "sample_debug",
        "status": "implemented",
    },
    "C-INIT-01": {
        "requirement": "FR-INIT-01",
        "scenario": "S-INIT-NORESET",
        "group": "FpRegFile.init",
        "points": ("init_prewrite", "init_first_write"),
        "observed_fields": ("io_readPorts_0..13_data", "io_debug_all_rdata_0..255", "clock"),
        "sampling": "pre_write_and_post_write_snapshot",
        "sampler": "sample_init",
        "status": "implemented",
    },
    "C-INIT-02": {
        "requirement": "FR-INIT-02",
        "scenario": "S-INIT-UPPER",
        "group": "FpRegFile.init",
        "points": (),
        "observed_fields": (),
        "sampling": "not_applicable",
        "sampler": "none",
        "status": "deferred",
        "reason": "OPEN-INIT-01: system initialisation sequence and pre-read unknown window are unconfirmed; no independent expected, so no bin is sampled.",
    },
}


class FpRegFileCoverageSampler:
    """Sampling entry points fed by the DUT monitor snapshot.

    The environment/monitor captures one immutable snapshot of the real ports
    (address, data, wen, debug outputs) on the sampling phase and calls the
    matching ``sample_*`` method exactly once per observed event.  Normalized
    bin keys (data class, port index, address class) are computed by the
    monitor from that same snapshot, not read back from the coverage model.
    """

    def __init__(self, backend=None, clock=None):
        self.backend = backend
        self.clock = clock
        self._groups = {}

    def _group(self, group_name):
        if group_name not in self._groups:
            definition = FUNCTIONAL_GROUPS[group_name]
            self._groups[group_name] = definition.instantiate(f"{definition.name}.sample")
        return self._groups[group_name]

    def instantiate_all(self):
        for group_name in FUNCTIONAL_GROUPS:
            self._group(group_name)
        return dict(self._groups)

    def bind_direct(self, pins):
        """Bind direct-signal points and register them with an Execution.

        Only signals that are observed unchanged (debug mirror, address
        boundaries) are bound directly.  Derived transaction attributes such as
        data/port/merge class are sampled from the monitor snapshot instead.
        """
        direct = {
            "FpRegFile.debug": {
                "debug_visibility": pins["io_debug_all_rdata_selected"],
            },
            "FpRegFile.port": {
                "address_boundary": pins["sampled_address"],
            },
        }
        for group_name, fields in direct.items():
            self._group(group_name).bind(
                trigger=RisingEdge(self.clock),
                fields=fields,
                strategy="auto",
            )
        return Execution(self.backend, coverage=list(self._groups.values()))

    def sample(self, group_name, **values):
        """Feed one monitor snapshot's normalized fields into a group."""
        return self._group(group_name).sample(**values)

    def sample_port_parallel(self, coverage="none"):
        return self.sample("FpRegFile.port", port_parallel=coverage)

    def sample_port_scope(self, observed="no_control_ports"):
        return self.sample("FpRegFile.port", port_scope=observed)

    def sample_mem_index(self, index_class, address):
        return self.sample(
            "FpRegFile.port",
            mem_index_class=index_class,
            address_boundary=_address_class(address),
        )

    def sample_input_domain(self, legal, wen_zero_no_write=False):
        values = {"input_legal_domain": legal}
        if wen_zero_no_write:
            values["input_legal_domain"] = "wen_zero_no_write"
        return self.sample("FpRegFile.input", **values)

    def sample_input_rejected(self):
        """Record a producer-side out-of-range offer rejected before any edge."""
        return self.sample("FpRegFile.input", input_legal_domain="addr_out_of_range")

    def sample_write(self, port, addr, data, accept="wen_one_commit"):
        return self.sample(
            "FpRegFile.write",
            write_port=port,
            write_data_class=data_class(data),
            write_addr_class=_address_class(addr),
            write_accept=accept,
        )

    def sample_persist(self, cycles):
        return self.sample("FpRegFile.write", persist_cycles=min(int(cycles), 3))

    def sample_read(self, port, addr, data, latch="address_changed"):
        return self.sample(
            "FpRegFile.read",
            read_port=port,
            read_addr_class=_address_class(addr),
            read_data_class=data_class(data),
            read_latch_change=latch,
        )

    def sample_read_follow(self, relation):
        return self.sample("FpRegFile.read", read_follow=relation)

    def sample_merge(self, width, pattern):
        return self.sample(
            "FpRegFile.merge",
            merge_width=width,
            merge_data_pattern=pattern,
        )

    def sample_merge_zero(self, zero_result):
        return self.sample("FpRegFile.merge_zero", merge_zero=zero_result)

    def sample_rw(self, relation, phase):
        return self.sample("FpRegFile.rw", rw_relation=relation, rw_phase=phase)

    def sample_debug(self, index, visibility="same_step_after_write"):
        index_class = "index_0" if index == 0 else ("index_255" if index == 255 else "index_random")
        return self.sample(
            "FpRegFile.debug",
            debug_index_class=index_class,
            debug_visibility=visibility,
        )

    def sample_init(self, prewrite=True, first_write=True):
        values = {}
        if prewrite:
            values["init_prewrite"] = "prewrite_unknown_not_compared"
        if first_write:
            values["init_first_write"] = "first_write_determined"
        return self.sample("FpRegFile.init", **values)


def data_class(value):
    """Map a 64-bit observed data word to a coverage equivalence class."""
    value &= DATA_ALL_ONES
    if value == DATA_ALL_ZERO:
        return "all_zero"
    if value == DATA_ALL_ONES:
        return "all_ones"
    if value == DATA_ALT_A:
        return "alt_a"
    if value == DATA_ALT_5:
        return "alt_5"
    if value == DATA_BIT0:
        return "bit0"
    if value == DATA_BIT63:
        return "bit63"
    return "random"


def _address_class(address):
    if address == 0:
        return "addr_0"
    if address == 255:
        return "addr_255"
    return "addr_mid"


def coverage_check_selfcheck():
    """Verify every checkpoint has a coverage-check entry with a real target.

    Implemented checks must point at an existing group/point and a sampling
    entry; deferred checks must carry a non-empty reason and no bins.  This is
    an auxiliary consistency check, not a functional PASS.
    """
    for checkpoint, check in COVERAGE_CHECKS.items():
        group_specs = check.get("groups")
        if group_specs is None:
            group_specs = ((check["group"], check["points"]),)
        for group_name, point_names_spec in group_specs:
            if group_name not in FUNCTIONAL_GROUPS:
                raise AssertionError(f"{checkpoint}: unknown group {group_name}")
            point_names = {point.name for point in FUNCTIONAL_GROUPS[group_name].points}
            for point_name in point_names_spec:
                if point_name not in point_names:
                    raise AssertionError(f"{checkpoint}: unknown point {group_name}.{point_name}")
        if check["status"] == "implemented":
            if not check["points"]:
                raise AssertionError(f"{checkpoint}: implemented check has no points")
            if check["sampling"] == "not_applicable":
                raise AssertionError(f"{checkpoint}: implemented check has no sampling phase")
            if not hasattr(FpRegFileCoverageSampler, check["sampler"]):
                raise AssertionError(f"{checkpoint}: missing sampler {check['sampler']}")
        elif check["status"] == "deferred":
            if check["points"]:
                raise AssertionError(f"{checkpoint}: deferred check must not claim bins")
            if not check.get("reason"):
                raise AssertionError(f"{checkpoint}: deferred check needs a reason")
        else:
            raise AssertionError(f"{checkpoint}: unknown status {check['status']}")
    return sorted(COVERAGE_CHECKS)


# ---------------------------------------------------------------------------
# Coverage policy and required joint observations.
#
# Every functional point uses the Toffee default goal of 100% and unit weight;
# no bin is ignored.  Wide data/address spaces are represented by the declared
# equivalence classes rather than by dropping bins.  Deferral applies only to
# the two open checkpoints (C-MERGE-02, C-INIT-02), which carry no bin.
# ---------------------------------------------------------------------------
COVERAGE_POLICY = {
    "goal": 100,
    "weight": 1,
    "ignored_bins": (),
    "notes": (
        "All implemented points must be hit by legal, independently compared scenarios; "
        "a bin hit alone is not a functional PASS."
    ),
}


# Joint observations that matter beyond single-dimension points.  Each entry is
# sampled from the same monitor snapshot as its constituent points, so the
# cross is an explicit review obligation rather than an inferred coincidence.
CROSS_COVERAGE = {
    "merge_width_x_data_pattern": {
        "group": "FpRegFile.merge",
        "points": ("merge_width", "merge_data_pattern"),
        "checkpoints": ("C-MERGE-01",),
        "scenarios": ("S-MERGE-OR",),
        "required": ("2xall_zero", "2xcomplementary", "3xall_ones", "7xall_zero", "7xalt_a"),
        "reason": "OR rule must hold for pair, small and full-width merges across identity/absorber/complementary data",
    },
    "rw_relation_x_phase": {
        "group": "FpRegFile.rw",
        "points": ("rw_relation", "rw_phase"),
        "checkpoints": ("C-RW-01",),
        "scenarios": ("S-RW-SAME", "S-RW-PRELATCH", "S-RW-OFFADDR"),
        "required": ("same_addr_this_cycle x pre_edge_old", "same_addr_this_cycle x post_edge_new", "prelatched_same_addr x post_edge_new", "offaddr x post_edge_new"),
        "reason": "old/new visibility must be checked together with the same-address and off-address relation",
    },
    "read_addr_x_data_class": {
        "group": "FpRegFile.read",
        "points": ("read_addr_class", "read_data_class"),
        "checkpoints": ("C-READ-02",),
        "scenarios": ("S-READ-DATA",),
        "required": ("addr_0 x all_zero", "addr_255 x all_ones", "addr_mid x alt_a", "addr_mid x alt_5"),
        "reason": "full 64-bit selection must be checked at both address boundaries and with distinguishable data classes",
    },
    "write_port_x_data_class": {
        "group": "FpRegFile.write",
        "points": ("write_port", "write_data_class"),
        "checkpoints": ("C-WRITE-01",),
        "scenarios": ("S-WRITE-SINGLE",),
        "required": ("port_0 x all_zero", "port_3 x all_ones", "port_6 x random", "any port x bit0", "any port x bit63"),
        "reason": "each write port must be checked with an OR-relevant and a boundary data word",
    },
}


def coverage_policy_selfcheck():
    """Verify the declared goal/weight/ignore policy and cross targets.

    This confirms the accounting: every cross names existing group points and
    checkpoints, required joint keys are non-empty, and no bin is ignored.
    """
    if COVERAGE_POLICY["goal"] != 100 or COVERAGE_POLICY["weight"] != 1:
        raise AssertionError("coverage policy must keep goal=100 and weight=1")
    if COVERAGE_POLICY["ignored_bins"]:
        raise AssertionError("no bin may be silently ignored")
    for cross_name, cross in CROSS_COVERAGE.items():
        group_name = cross["group"]
        if group_name not in FUNCTIONAL_GROUPS:
            raise AssertionError(f"{cross_name}: unknown group {group_name}")
        point_names = {point.name for point in FUNCTIONAL_GROUPS[group_name].points}
        for point_name in cross["points"]:
            if point_name not in point_names:
                raise AssertionError(f"{cross_name}: unknown point {point_name}")
        for checkpoint in cross["checkpoints"]:
            if checkpoint not in COVERAGE_CHECKS:
                raise AssertionError(f"{cross_name}: unknown checkpoint {checkpoint}")
        for scenario in cross["scenarios"]:
            if not scenario.startswith("S-"):
                raise AssertionError(f"{cross_name}: malformed scenario {scenario}")
        if not cross["required"]:
            raise AssertionError(f"{cross_name}: required joint keys must not be empty")
    return sorted(CROSS_COVERAGE)
