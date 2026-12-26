"""Functional coverage model for the FrontendBridge Toffee UT.

Traceability (behavior family -> checkpoints -> requirements):
- G-A-TRANSPORT -> C-A-TRANSPORT / C-A-FIELDS / C-A-BACKPRESSURE -> FBR-INT-01 / 07 / 08
- G-D-TRANSPORT -> C-D-TRANSPORT / C-D-FIELDS / C-D-BACKPRESSURE -> FBR-INT-02 / 09 / 10
- G-FIXED-FIELDS -> C-FIXED-FIELDS -> FBR-INT-03
- G-INDEPENDENCE -> C-INDEPENDENCE -> FBR-INT-05
- G-CAPACITY -> C-CAPACITY -> FBR-INT-06
- G-RESET -> C-RESET -> FBR-INT-04 is open/deferred (no independent reset contract);
  it has no formal bins and must not be counted as functional coverage credit.

Observation objects are the real exported top-level ports of FrontendBridge only.
Unexported fields (ICache A mask/data, ICacheCtrl A param/corrupt, InstrUncache A
opcode/size/source/mask/data, ICache D param/size/sink, InstrUncache D
opcode/param/size/sink) and the missing in_d_ready ports of ICache/InstrUncache
remain OBS gaps and are not sampled here.

Sampling model:
- Formal groups are transaction-level: the environment Monitor captures one pre-edge
  snapshot of the exported ports, compares it through the independent ledger, and
  calls the matching sample_* helper on the same consumption path.
- AUX_SELFTEST is an auxiliary self-check group declared with capture=False; it is
  only used for local sampling/assertion checks and is not formal coverage credit.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution

# ---------------------------------------------------------------------------
# Encodings shared by the semantic fields and the sampling helpers.
# ---------------------------------------------------------------------------
PATH_ICACHE = 0
PATH_ICACHECTRL = 1
PATH_INSTR_UNCACHE = 2

PATH_NAMES = {
    PATH_ICACHE: "icache",
    PATH_ICACHECTRL: "icachectrl",
    PATH_INSTR_UNCACHE: "instr_uncache",
}

# Exported top-level port prefixes (DUT view: auto_<path>).
A_PORT_PREFIXES = {
    PATH_ICACHE: "auto_icache",
    PATH_ICACHECTRL: "auto_icachectrl",
    PATH_INSTR_UNCACHE: "auto_instr_uncache",
}
D_PORT_PREFIXES = {
    PATH_ICACHE: "auto_icache",
    PATH_ICACHECTRL: "auto_icachectrl",
    PATH_INSTR_UNCACHE: "auto_instr_uncache",
}

# A-channel event codes sampled on exported A ports at posedge clock (reset=0, pre-edge).
A_EVENT_ACCEPT = 0
A_EVENT_DELIVER = 1
A_EVENT_BACKPRESSURE = 2
A_EVENT_SAME_CYCLE = 3
A_EVENT_REJECT_FULL = 4

# D-channel event codes sampled on exported D ports at posedge clock (reset=0, pre-edge).
D_EVENT_ACCEPT = 0
D_EVENT_DELIVER = 1
D_EVENT_BACKPRESSURE = 2
D_EVENT_NOREADY_CONSUME = 3
D_EVENT_SAME_CYCLE = 4
D_EVENT_REJECT_FULL = 5

TRAFFIC_SINGLE = 0
TRAFFIC_BURST = 1

BP_ONE_CYCLE = 0
BP_MULTI_CYCLE = 1

FIXED_ICACHE_A = 0
FIXED_INSTR_UNCACHE_A = 1
FIXED_ICACHECTRL_D = 2

# Capacity path/direction ids: A of the three buffers plus ICacheCtrl D.
CAP_ICACHE_A = 0
CAP_ICACHECTRL_A = 1
CAP_INSTR_UNCACHE_A = 2
CAP_ICACHECTRL_D = 3

CAP_EVENT_ACCEPT = 0
CAP_EVENT_REJECT_FULL = 1
CAP_EVENT_DEQUEUE_RECOVERY = 2
CAP_EVENT_SAME_CYCLE = 3

# Sentinel for fields that are not applicable to the current sample; it matches no bin.
NOT_APPLICABLE = -1

# Real exported port groups observed by each formal coverage group.
OBSERVED_PORTS = {
    "a_transport": (
        "auto_icache_in_a_valid/ready/bits_*",
        "auto_icache_out_a_valid/ready/bits_*",
        "auto_icachectrl_in_a_valid/ready/bits_*",
        "auto_icachectrl_out_a_valid/ready/bits_*",
        "auto_instr_uncache_in_a_valid/ready/bits_*",
        "auto_instr_uncache_out_a_valid/ready/bits_*",
    ),
    "d_transport": (
        "auto_icache_out_d_valid/ready/bits_*",
        "auto_icache_in_d_valid/bits_*",
        "auto_icachectrl_out_d_valid/ready/bits_*",
        "auto_icachectrl_in_d_valid/ready/bits_*",
        "auto_instr_uncache_out_d_valid/ready/bits_*",
        "auto_instr_uncache_in_d_valid/bits_*",
    ),
    "fixed_fields": (
        "auto_icache_out_a_bits_opcode/param/size/user_reqSource/corrupt",
        "auto_instr_uncache_out_a_bits_param/corrupt",
        "auto_icachectrl_in_d_bits_param/sink/denied/corrupt",
    ),
    "independence": (
        "all three auto_<path>_in_a/out_a/out_d/in_d valid/ready ports",
    ),
    "capacity": (
        "auto_<path>_in_a_ready",
        "auto_<path>_out_a_valid/ready",
        "auto_icachectrl_out_d_valid/ready",
        "auto_icachectrl_in_d_valid/ready",
    ),
}

# ---------------------------------------------------------------------------
# Formal functional coverage groups (one per applicable behavior family).
# ---------------------------------------------------------------------------
A_TRANSPORT = CoverGroupDef(
    "a_transport",
    (
        CoverPointDef(
            "a_event",
            {
                "accept": Bin.values(A_EVENT_ACCEPT),
                "deliver": Bin.values(A_EVENT_DELIVER),
                "backpressure_hold": Bin.values(A_EVENT_BACKPRESSURE),
                "same_cycle": Bin.values(A_EVENT_SAME_CYCLE),
                "reject_full": Bin.values(A_EVENT_REJECT_FULL),
            },
            description="C-A-TRANSPORT / C-A-BACKPRESSURE / C-CAPACITY (FBR-INT-01/08/06): A-channel handshake, backpressure hold, same-cycle and full-reject events on exported auto_*_in_a/out_a ports",
        ),
        CoverPointDef(
            "a_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-A-TRANSPORT / C-A-FIELDS / C-A-BACKPRESSURE / C-INDEPENDENCE (FBR-INT-01/07/08/05): exported A path with auto_<path>_in_a_* and auto_<path>_out_a_*",
        ),
        CoverPointDef(
            "a_path_event",
            {
                "icache_accept": Bin.values(0),
                "icache_deliver": Bin.values(1),
                "icache_backpressure_hold": Bin.values(2),
                "icache_same_cycle": Bin.values(3),
                "icache_reject_full": Bin.values(4),
                "icachectrl_accept": Bin.values(5),
                "icachectrl_deliver": Bin.values(6),
                "icachectrl_backpressure_hold": Bin.values(7),
                "icachectrl_same_cycle": Bin.values(8),
                "icachectrl_reject_full": Bin.values(9),
                "instr_uncache_accept": Bin.values(10),
                "instr_uncache_deliver": Bin.values(11),
                "instr_uncache_backpressure_hold": Bin.values(12),
                "instr_uncache_same_cycle": Bin.values(13),
                "instr_uncache_reject_full": Bin.values(14),
            },
            description="C-A-TRANSPORT / C-A-BACKPRESSURE / C-CAPACITY (FBR-INT-01/08/06): cross of exported A path x event class, samples S-A-SINGLE/S-A-BURST/S-A-BACKPRESSURE/S-CAPACITY-A/S-CAPACITY-SAME-CYCLE",
        ),
        CoverPointDef(
            "a_traffic",
            {
                "single": Bin.values(TRAFFIC_SINGLE),
                "burst": Bin.values(TRAFFIC_BURST),
            },
            description="C-A-TRANSPORT (FBR-INT-01): single request vs continuous burst on exported A path, scenarios S-A-SINGLE and S-A-BURST",
        ),
        CoverPointDef(
            "a_field_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-A-FIELDS (FBR-INT-07): exported A passthrough fields compared per path at out_a handshake, scenario S-A-FIELDS; unexported fields stay OBS gap",
        ),
        CoverPointDef(
            "a_backpressure_len",
            {
                "one_cycle": Bin.values(BP_ONE_CYCLE),
                "multi_cycle": Bin.values(BP_MULTI_CYCLE),
            },
            description="C-A-BACKPRESSURE (FBR-INT-08): out_a_ready=0 hold window length on exported A output, scenario S-A-BACKPRESSURE",
        ),
        CoverPointDef(
            "a_backpressure_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-A-BACKPRESSURE (FBR-INT-08): exported out_a backpressure hold observed per path, scenario S-A-BACKPRESSURE",
        ),
        CoverPointDef(
            "a_capacity_occupancy",
            {
                "empty": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "full": Bin.values(4),
            },
            description="C-CAPACITY (FBR-INT-06): candidate occupancy 0..4 on exported A path from independent ledger, scenarios S-CAPACITY-A/S-CAPACITY-SAME-CYCLE",
        ),
        CoverPointDef(
            "a_capacity_full_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-CAPACITY (FBR-INT-06): full boundary in_a_ready=0 with in_a_valid=1 observed per exported A path, scenario S-CAPACITY-A",
        ),
    ),
)

D_TRANSPORT = CoverGroupDef(
    "d_transport",
    (
        CoverPointDef(
            "d_event",
            {
                "accept": Bin.values(D_EVENT_ACCEPT),
                "deliver": Bin.values(D_EVENT_DELIVER),
                "backpressure_hold": Bin.values(D_EVENT_BACKPRESSURE),
                "noready_consume": Bin.values(D_EVENT_NOREADY_CONSUME),
                "same_cycle": Bin.values(D_EVENT_SAME_CYCLE),
                "reject_full": Bin.values(D_EVENT_REJECT_FULL),
            },
            description="C-D-TRANSPORT / C-D-BACKPRESSURE / C-CAPACITY (FBR-INT-02/10/06): D-channel accept, deliver, ICacheCtrl backpressure, no-ready per-cycle consume and full-reject events on exported auto_*_out_d/in_d ports",
        ),
        CoverPointDef(
            "d_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-D-TRANSPORT / C-D-FIELDS / C-D-BACKPRESSURE / C-INDEPENDENCE (FBR-INT-02/09/10/05): exported D path with auto_<path>_out_d_* and auto_<path>_in_d_*",
        ),
        CoverPointDef(
            "d_path_event",
            {
                "icache_accept": Bin.values(0),
                "icache_noready_consume": Bin.values(3),
                "icache_same_cycle": Bin.values(4),
                "icachectrl_accept": Bin.values(6),
                "icachectrl_deliver": Bin.values(7),
                "icachectrl_backpressure_hold": Bin.values(8),
                "icachectrl_same_cycle": Bin.values(10),
                "icachectrl_reject_full": Bin.values(11),
                "instr_uncache_accept": Bin.values(12),
                "instr_uncache_noready_consume": Bin.values(15),
                "instr_uncache_same_cycle": Bin.values(16),
            },
            description="C-D-TRANSPORT / C-D-BACKPRESSURE / C-CAPACITY (FBR-INT-02/10/06): cross of exported D path x reachable event class, samples S-D-SINGLE/S-D-BURST/S-D-BACKPRESSURE-ICACHECTRL/S-D-NOREADY/S-CAPACITY-D-ICACHECTRL/S-CAPACITY-SAME-CYCLE",
        ),
        CoverPointDef(
            "d_traffic",
            {
                "single": Bin.values(TRAFFIC_SINGLE),
                "burst": Bin.values(TRAFFIC_BURST),
            },
            description="C-D-TRANSPORT (FBR-INT-02): single response vs continuous burst on exported D path, scenarios S-D-SINGLE and S-D-BURST",
        ),
        CoverPointDef(
            "d_field_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-D-FIELDS (FBR-INT-09): exported D passthrough fields compared per path, scenario S-D-FIELDS; unexported fields stay OBS gap",
        ),
        CoverPointDef(
            "d_backpressure_kind",
            {
                "icache_noready": Bin.values(PATH_ICACHE),
                "icachectrl_hold": Bin.values(PATH_ICACHECTRL),
                "instr_uncache_noready": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-D-BACKPRESSURE (FBR-INT-10): ICacheCtrl in_d_ready=0 hold and ICache/InstrUncache no-ready per-cycle observation, scenarios S-D-BACKPRESSURE-ICACHECTRL and S-D-NOREADY",
        ),
        CoverPointDef(
            "d_backpressure_len",
            {
                "one_cycle": Bin.values(BP_ONE_CYCLE),
                "multi_cycle": Bin.values(BP_MULTI_CYCLE),
            },
            description="C-D-BACKPRESSURE (FBR-INT-10): ICacheCtrl in_d_ready=0 hold window length, scenario S-D-BACKPRESSURE-ICACHECTRL",
        ),
        CoverPointDef(
            "d_capacity_occupancy",
            {
                "empty": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "full": Bin.values(4),
            },
            description="C-CAPACITY (FBR-INT-06): candidate occupancy 0..4 on exported ICacheCtrl D path from independent ledger, scenario S-CAPACITY-D-ICACHECTRL; ICache/InstrUncache D full boundary remains gap",
        ),
        CoverPointDef(
            "d_capacity_full_path",
            {
                "icachectrl": Bin.values(PATH_ICACHECTRL),
            },
            description="C-CAPACITY (FBR-INT-06): full boundary out_d_ready=0 with out_d_valid=1 on exported ICacheCtrl D path, scenario S-CAPACITY-D-ICACHECTRL",
        ),
    ),
)

FIXED_FIELDS = CoverGroupDef(
    "fixed_fields",
    (
        CoverPointDef(
            "fixed_path",
            {
                "icache_a": Bin.values(FIXED_ICACHE_A),
                "instr_uncache_a": Bin.values(FIXED_INSTR_UNCACHE_A),
                "icachectrl_d": Bin.values(FIXED_ICACHECTRL_D),
            },
            description="C-FIXED-FIELDS (FBR-INT-03): exported fixed fields checked on ICache A, InstrUncache A and ICacheCtrl D outputs, scenarios S-FIXED-ICACHE-A/S-FIXED-INSTRUNCACHE-A/S-FIXED-ICACHECTRL-D",
        ),
        CoverPointDef(
            "fixed_backpressure",
            {
                "normal": Bin.values(0),
                "backpressure": Bin.values(1),
            },
            description="C-FIXED-FIELDS (FBR-INT-03): exported fixed fields checked at a normal handshake and across a backpressure window",
        ),
        CoverPointDef(
            "fixed_path_backpressure",
            {
                "icache_a_normal": Bin.values(0),
                "icache_a_backpressure": Bin.values(1),
                "instr_uncache_a_normal": Bin.values(2),
                "instr_uncache_a_backpressure": Bin.values(3),
                "icachectrl_d_normal": Bin.values(4),
                "icachectrl_d_backpressure": Bin.values(5),
            },
            description="C-FIXED-FIELDS (FBR-INT-03): cross of fixed-field output path x backpressure presence, exported fields only; unexported mask/data/opcode/size/source remain OBS gap",
        ),
    ),
)

INDEPENDENCE = CoverGroupDef(
    "independence",
    (
        CoverPointDef(
            "indep_active_paths",
            {
                "two_paths": Bin.values(2),
                "three_paths": Bin.values(3),
            },
            description="C-INDEPENDENCE (FBR-INT-05): number of exported paths active in the same sampled cycle, scenarios S-INDEPENDENCE-AD and S-INDEPENDENCE-STALL",
        ),
        CoverPointDef(
            "indep_direction_mode",
            {
                "a_only": Bin.values(0),
                "d_only": Bin.values(1),
                "a_and_d": Bin.values(2),
            },
            description="C-INDEPENDENCE (FBR-INT-05): direction concurrency mode across exported A/D ports, scenario S-INDEPENDENCE-AD",
        ),
        CoverPointDef(
            "indep_concurrent_mode",
            {
                "two_paths_ad": Bin.values(0),
                "three_paths_a": Bin.values(1),
                "three_paths_d": Bin.values(2),
                "three_paths_ad": Bin.values(3),
            },
            description="C-INDEPENDENCE (FBR-INT-05): cross of active path count and A/D direction mode, scenario S-INDEPENDENCE-AD",
        ),
        CoverPointDef(
            "indep_stall_path",
            {
                "icache_a": Bin.values(PATH_ICACHE),
                "icachectrl_a": Bin.values(PATH_ICACHECTRL),
                "instr_uncache_a": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="C-INDEPENDENCE (FBR-INT-05): exported A path held at full/stall while other paths stay active, scenario S-INDEPENDENCE-STALL",
        ),
        CoverPointDef(
            "indep_stall_isolated",
            {
                "observed": Bin.values(1),
            },
            description="C-INDEPENDENCE (FBR-INT-05): other exported paths completed without ledger difference while one A path was stalled, scenario S-INDEPENDENCE-STALL",
        ),
    ),
)

CAPACITY = CoverGroupDef(
    "capacity",
    (
        CoverPointDef(
            "cap_path_dir",
            {
                "icache_a": Bin.values(CAP_ICACHE_A),
                "icachectrl_a": Bin.values(CAP_ICACHECTRL_A),
                "instr_uncache_a": Bin.values(CAP_INSTR_UNCACHE_A),
                "icachectrl_d": Bin.values(CAP_ICACHECTRL_D),
            },
            description="C-CAPACITY (FBR-INT-06): exported capacity-bounded path/direction, scenarios S-CAPACITY-A and S-CAPACITY-D-ICACHECTRL",
        ),
        CoverPointDef(
            "cap_occupancy",
            {
                "empty": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "full": Bin.values(4),
            },
            description="C-CAPACITY (FBR-INT-06): independent-ledger occupancy 0..4 on exported capacity-bounded path, scenarios S-CAPACITY-A/S-CAPACITY-D-ICACHECTRL/S-CAPACITY-SAME-CYCLE",
        ),
        CoverPointDef(
            "cap_event",
            {
                "accept_not_full": Bin.values(CAP_EVENT_ACCEPT),
                "reject_full": Bin.values(CAP_EVENT_REJECT_FULL),
                "dequeue_recovery": Bin.values(CAP_EVENT_DEQUEUE_RECOVERY),
                "same_cycle": Bin.values(CAP_EVENT_SAME_CYCLE),
            },
            description="C-CAPACITY (FBR-INT-06): accept below capacity, reject at full, dequeue recovery and same-cycle enq/deq boundary events, scenarios S-CAPACITY-A/S-CAPACITY-D-ICACHECTRL/S-CAPACITY-SAME-CYCLE",
        ),
        CoverPointDef(
            "cap_path_event",
            {
                "icache_a_accept_not_full": Bin.values(0),
                "icache_a_reject_full": Bin.values(1),
                "icache_a_dequeue_recovery": Bin.values(2),
                "icache_a_same_cycle": Bin.values(3),
                "icachectrl_a_accept_not_full": Bin.values(4),
                "icachectrl_a_reject_full": Bin.values(5),
                "icachectrl_a_dequeue_recovery": Bin.values(6),
                "icachectrl_a_same_cycle": Bin.values(7),
                "instr_uncache_a_accept_not_full": Bin.values(8),
                "instr_uncache_a_reject_full": Bin.values(9),
                "instr_uncache_a_dequeue_recovery": Bin.values(10),
                "instr_uncache_a_same_cycle": Bin.values(11),
                "icachectrl_d_accept_not_full": Bin.values(12),
                "icachectrl_d_reject_full": Bin.values(13),
                "icachectrl_d_dequeue_recovery": Bin.values(14),
                "icachectrl_d_same_cycle": Bin.values(15),
            },
            description="C-CAPACITY (FBR-INT-06): cross of exported capacity-bounded path/direction x boundary event; ICache/InstrUncache D full boundary is excluded as OBS gap",
        ),
    ),
)

# ---------------------------------------------------------------------------
# Auxiliary self-check coverage group (capture=False, not formal coverage credit).
# ---------------------------------------------------------------------------
AUX_SELFTEST = CoverGroupDef(
    "aux_selftest",
    (
        CoverPointDef(
            "aux_path",
            {
                "icache": Bin.values(PATH_ICACHE),
                "icachectrl": Bin.values(PATH_ICACHECTRL),
                "instr_uncache": Bin.values(PATH_INSTR_UNCACHE),
            },
            description="AUX self-check only (not functional coverage credit): local sampling/report assertion",
        ),
        CoverPointDef(
            "aux_event",
            {
                "accept": Bin.values(A_EVENT_ACCEPT),
                "deliver": Bin.values(A_EVENT_DELIVER),
            },
            description="AUX self-check only (not functional coverage credit): local sampling/report assertion",
        ),
    ),
)

FORMAL_GROUPS = (
    ("frontendbridge.a_transport", A_TRANSPORT),
    ("frontendbridge.d_transport", D_TRANSPORT),
    ("frontendbridge.fixed_fields", FIXED_FIELDS),
    ("frontendbridge.independence", INDEPENDENCE),
    ("frontendbridge.capacity", CAPACITY),
)

AUXILIARY_GROUPS = (
    ("frontendbridge.aux_selftest", AUX_SELFTEST),
)

# Traceability table kept next to the definitions so batch checks can reconcile
# behavior family, checkpoint, requirement, scenario and coverage group.
CHECKPOINT_TRACEABILITY = {
    "C-A-TRANSPORT": ("G-A-TRANSPORT", "FBR-INT-01", ("S-A-SINGLE", "S-A-BURST"), "a_transport"),
    "C-A-FIELDS": ("G-A-TRANSPORT", "FBR-INT-07", ("S-A-FIELDS",), "a_transport"),
    "C-A-BACKPRESSURE": ("G-A-TRANSPORT", "FBR-INT-08", ("S-A-BACKPRESSURE",), "a_transport"),
    "C-D-TRANSPORT": ("G-D-TRANSPORT", "FBR-INT-02", ("S-D-SINGLE", "S-D-BURST"), "d_transport"),
    "C-D-FIELDS": ("G-D-TRANSPORT", "FBR-INT-09", ("S-D-FIELDS",), "d_transport"),
    "C-D-BACKPRESSURE": ("G-D-TRANSPORT", "FBR-INT-10", ("S-D-BACKPRESSURE-ICACHECTRL", "S-D-NOREADY"), "d_transport"),
    "C-FIXED-FIELDS": ("G-FIXED-FIELDS", "FBR-INT-03", ("S-FIXED-ICACHE-A", "S-FIXED-INSTRUNCACHE-A", "S-FIXED-ICACHECTRL-D"), "fixed_fields"),
    "C-INDEPENDENCE": ("G-INDEPENDENCE", "FBR-INT-05", ("S-INDEPENDENCE-AD", "S-INDEPENDENCE-STALL"), "independence"),
    "C-CAPACITY": ("G-CAPACITY", "FBR-INT-06", ("S-CAPACITY-A", "S-CAPACITY-D-ICACHECTRL", "S-CAPACITY-SAME-CYCLE"), "capacity"),
}

DEFERRED_CHECKPOINTS = {
    "C-RESET": {
        "behavior_group": "G-RESET",
        "requirement": "FBR-INT-04",
        "scenarios": ("S-RESET-EMPTY", "S-RESET-INFLIGHT"),
        "reason": "open reset contract; no formal bins until independent reset semantics are confirmed",
    },
}


# Checkpoint -> formal coverage group -> planned sampling entry. The sample entry
# functions take pre-edge snapshots of the real exported ports only; valid
# conditions and comparison locations match the design checkpoints.
CHECKPOINT_SAMPLING = {
    "C-A-TRANSPORT": {
        "behavior_group": "G-A-TRANSPORT",
        "requirement": "FBR-INT-01",
        "group": "a_transport",
        "sample_entry": "sample_a_transport (a_events_from_snapshot)",
        "sampling_phase": "posedge clock, reset=0, pre-edge exported auto_<path>_in_a/out_a ports",
        "valid_condition": "in_a_valid&&in_a_ready accept; out_a_valid&&out_a_ready deliver; out_a_valid&&!out_a_ready hold",
        "comparison_location": "independent per-path A FIFO ledger in env Monitor/checker",
    },
    "C-A-FIELDS": {
        "behavior_group": "G-A-TRANSPORT",
        "requirement": "FBR-INT-07",
        "group": "a_transport",
        "sample_entry": "sample_a_transport(field_checked=True)",
        "sampling_phase": "posedge clock, reset=0, pre-edge out_a handshake payload",
        "valid_condition": "out_a_valid&&out_a_ready handshake for exported passthrough fields only",
        "comparison_location": "independent input history per-path field comparison",
    },
    "C-A-BACKPRESSURE": {
        "behavior_group": "G-A-TRANSPORT",
        "requirement": "FBR-INT-08",
        "group": "a_transport",
        "sample_entry": "sample_a_transport(bp_len=...)",
        "sampling_phase": "every posedge clock in out_a_ready=0 window, reset=0, pre-edge",
        "valid_condition": "out_a_valid&&!out_a_ready hold cycles, then recovery handshake",
        "comparison_location": "per-cycle stability comparator plus independent ledger",
    },
    "C-D-TRANSPORT": {
        "behavior_group": "G-D-TRANSPORT",
        "requirement": "FBR-INT-02",
        "group": "d_transport",
        "sample_entry": "sample_d_transport (d_events_from_snapshot)",
        "sampling_phase": "posedge clock, reset=0, pre-edge exported auto_<path>_out_d/in_d ports",
        "valid_condition": "out_d_valid&&out_d_ready accept; ICacheCtrl in_d_valid&&in_d_ready deliver; ICache/InstrUncache in_d_valid per-cycle consume",
        "comparison_location": "independent per-path D FIFO ledger in env Monitor/checker",
    },
    "C-D-FIELDS": {
        "behavior_group": "G-D-TRANSPORT",
        "requirement": "FBR-INT-09",
        "group": "d_transport",
        "sample_entry": "sample_d_transport(field_checked=True)",
        "sampling_phase": "posedge clock, reset=0, pre-edge in_d handshake (ICacheCtrl) or in_d_valid per-cycle (no-ready paths)",
        "valid_condition": "ICacheCtrl in_d_valid&&in_d_ready; ICache/InstrUncache in_d_valid per cycle; exported passthrough fields only",
        "comparison_location": "independent input history per-path field comparison",
    },
    "C-D-BACKPRESSURE": {
        "behavior_group": "G-D-TRANSPORT",
        "requirement": "FBR-INT-10",
        "group": "d_transport",
        "sample_entry": "sample_d_transport(bp_len=...)",
        "sampling_phase": "every posedge clock in ICacheCtrl in_d_ready=0 window and every no-ready in_d_valid cycle, reset=0, pre-edge",
        "valid_condition": "ICacheCtrl in_d_valid&&!in_d_ready hold then handshake; ICache/InstrUncache in_d_valid per-cycle observation",
        "comparison_location": "per-cycle stability comparator for ICacheCtrl plus independent ledger; no-ready per-cycle reconciliation",
    },
    "C-FIXED-FIELDS": {
        "behavior_group": "G-FIXED-FIELDS",
        "requirement": "FBR-INT-03",
        "group": "fixed_fields",
        "sample_entry": "sample_fixed_fields (FIXED_ICACHE_A/FIXED_INSTR_UNCACHE_A/FIXED_ICACHECTRL_D)",
        "sampling_phase": "posedge clock, reset=0, pre-edge out_a/in_d exported fixed fields",
        "valid_condition": "ICache/InstrUncache A out_a handshake; ICacheCtrl D in_d handshake; backpressure window also checked",
        "comparison_location": "independent fixed-field rule table (inferred from RTL/Scala)",
    },
    "C-INDEPENDENCE": {
        "behavior_group": "G-INDEPENDENCE",
        "requirement": "FBR-INT-05",
        "group": "independence",
        "sample_entry": "sample_independence (independence_from_snapshot)",
        "sampling_phase": "same posedge clock, reset=0, pre-edge snapshot of all exported in/out ports",
        "valid_condition": "two or three paths active in same cycle; A/D mixed; stalled A path with other paths active",
        "comparison_location": "three independent per-path ledgers compared for cross-path effect",
    },
    "C-CAPACITY": {
        "behavior_group": "G-CAPACITY",
        "requirement": "FBR-INT-06",
        "group": "capacity",
        "sample_entry": "sample_capacity(path_dir, occupancy, event)",
        "sampling_phase": "posedge clock, reset=0, pre-edge exported in_a/out_a and ICacheCtrl out_d/in_d ports",
        "valid_condition": "empty/not-full/full boundary, reject at full, dequeue recovery, same-cycle enq/deq on capacity-bounded paths",
        "comparison_location": "independent FIFO ledger records only handshake-accepted entries and full reject",
    },
}


COVERAGE_POLICY = {
    "goal": "default 100% for every formal coverage point and cross; no lowered goal",
    "hit_threshold": "at least one legal sampled hit per formal bin; a reached bin is not a comparison or DUT pass",
    "weight": "default equal weight; never used to mask unreached formal bins",
    "ignore": "none on formal groups; OBS gaps and deferred C-RESET are excluded by specification, not by ignore",
    "cross_scope": "explicit composite-field crosses limited to reachable path x event and path x boundary combinations; no full Cartesian product",
}

LEGAL_STIMULUS = {
    "C-A-TRANSPORT": "S-A-SINGLE/S-A-BURST: reset=0, legal valid&&ready accept on exported auto_<path>_in_a, out_a_ready allowed, distinct exported identities",
    "C-A-FIELDS": "S-A-FIELDS: varying exported passthrough fields on each A path with out_a handshake",
    "C-A-BACKPRESSURE": "S-A-BACKPRESSURE: accepted A request, out_a_ready=0 for 1 cycle and multiple cycles, then recovery",
    "C-D-TRANSPORT": "S-D-SINGLE/S-D-BURST: reset=0, legal out_d accept, ICacheCtrl in_d_ready allowed, ICache/InstrUncache per-cycle in_d_valid",
    "C-D-FIELDS": "S-D-FIELDS: varying exported passthrough fields on each D path at out_d accept and in_d observation",
    "C-D-BACKPRESSURE": "S-D-BACKPRESSURE-ICACHECTRL/S-D-NOREADY: ICacheCtrl in_d_ready=0 for 1/multiple cycles then recovery; no-ready per-cycle observation",
    "C-FIXED-FIELDS": "S-FIXED-ICACHE-A/S-FIXED-INSTRUNCACHE-A/S-FIXED-ICACHECTRL-D: legal handshakes with varied passthrough inputs and backpressure",
    "C-INDEPENDENCE": "S-INDEPENDENCE-AD/S-INDEPENDENCE-STALL: concurrent three-path A/D legal traffic, mixed backpressure phases, one stalled A path",
    "C-CAPACITY": "S-CAPACITY-A/S-CAPACITY-D-ICACHECTRL/S-CAPACITY-SAME-CYCLE: downstream ready=0 until candidate capacity 4, reject, recovery and same-cycle enq/deq",
}


def validate_traceability():
    """Return missing checkpoint links between design checkpoints and coverage code.

    This only checks that active checkpoints are represented in the model and
    that deferred checkpoints are explicitly excluded; it is not run evidence.
    """
    active = set(CHECKPOINT_TRACEABILITY)
    missing_sampling = sorted(active - set(CHECKPOINT_SAMPLING))
    missing_legal = sorted(active - set(LEGAL_STIMULUS))
    missing_deferred = sorted(set(DEFERRED_CHECKPOINTS) - {"C-RESET"})
    return {
        "missing_sampling": missing_sampling,
        "missing_legal_stimulus": missing_legal,
        "missing_deferred": missing_deferred,
    }


def instantiate_formal_groups():
    """Instantiate every formal coverage group with its stable report name."""
    return [(name, group_def.instantiate(name)) for name, group_def in FORMAL_GROUPS]


def instantiate_auxiliary_groups():
    """Instantiate auxiliary self-check groups; they are never formal credit."""
    return [
        (name, group_def.instantiate(name, capture=False))
        for name, group_def in AUXILIARY_GROUPS
    ]


def make_execution(backend, groups):
    """Build a Toffee Execution that registers the given instantiated groups."""
    return Execution(backend, coverage=[group for _, group in groups])


def _sample(group, fields):
    """Send one classified snapshot to an instantiated Toffee coverage group."""
    try:
        return group.sample(fields)
    except TypeError:
        return group.sample(**fields)


def a_events_from_snapshot(snapshot):
    """Classify exported A-channel port snapshot into (path, event) pairs.

    snapshot maps real top-level port names (for example
    auto_icache_in_a_valid / auto_icache_out_a_ready) to their pre-edge values.
    """
    events = []
    for path, prefix in A_PORT_PREFIXES.items():
        in_valid = bool(snapshot.get(prefix + "_in_a_valid", 0))
        in_ready = bool(snapshot.get(prefix + "_in_a_ready", 0))
        out_valid = bool(snapshot.get(prefix + "_out_a_valid", 0))
        out_ready = bool(snapshot.get(prefix + "_out_a_ready", 0))
        accept = in_valid and in_ready
        deliver = out_valid and out_ready
        if accept:
            events.append((path, A_EVENT_ACCEPT))
        if deliver:
            events.append((path, A_EVENT_DELIVER))
        if out_valid and not out_ready:
            events.append((path, A_EVENT_BACKPRESSURE))
        if accept and deliver:
            events.append((path, A_EVENT_SAME_CYCLE))
        if in_valid and not in_ready:
            events.append((path, A_EVENT_REJECT_FULL))
    return events


def d_events_from_snapshot(snapshot):
    """Classify exported D-channel port snapshot into (path, event) pairs."""
    events = []
    for path, prefix in D_PORT_PREFIXES.items():
        out_valid = bool(snapshot.get(prefix + "_out_d_valid", 0))
        out_ready = bool(snapshot.get(prefix + "_out_d_ready", 0))
        in_valid = bool(snapshot.get(prefix + "_in_d_valid", 0))
        accept = out_valid and out_ready
        if path == PATH_ICACHECTRL:
            in_ready = bool(snapshot.get("auto_icachectrl_in_d_ready", 0))
            deliver = in_valid and in_ready
            backpressure = in_valid and not in_ready
            noready_consume = False
        else:
            deliver = False
            backpressure = False
            # Candidate premise: no in_d_ready port, internal second stage always accepts.
            noready_consume = in_valid
        if accept:
            events.append((path, D_EVENT_ACCEPT))
        if deliver:
            events.append((path, D_EVENT_DELIVER))
        if backpressure:
            events.append((path, D_EVENT_BACKPRESSURE))
        if noready_consume:
            events.append((path, D_EVENT_NOREADY_CONSUME))
        if accept and (deliver or noready_consume):
            events.append((path, D_EVENT_SAME_CYCLE))
        if out_valid and not out_ready:
            events.append((path, D_EVENT_REJECT_FULL))
    return events


def sample_a_transport(group, snapshot, *, traffic=TRAFFIC_SINGLE, bp_len=NOT_APPLICABLE,
                       occupancy=NOT_APPLICABLE, field_checked=False):
    """Sample A-channel events from an exported port snapshot."""
    events = a_events_from_snapshot(snapshot)
    for path, event in events:
        fields = {
            "a_event": event,
            "a_path": path,
            "a_path_event": path * 5 + event,
            "a_traffic": traffic,
            "a_field_path": path if field_checked else NOT_APPLICABLE,
            "a_backpressure_len": bp_len if event == A_EVENT_BACKPRESSURE else NOT_APPLICABLE,
            "a_backpressure_path": path if event == A_EVENT_BACKPRESSURE else NOT_APPLICABLE,
            "a_capacity_occupancy": occupancy if event in (A_EVENT_ACCEPT, A_EVENT_DELIVER) else NOT_APPLICABLE,
            "a_capacity_full_path": path if event == A_EVENT_REJECT_FULL else NOT_APPLICABLE,
        }
        _sample(group, fields)
    return events


def sample_d_transport(group, snapshot, *, traffic=TRAFFIC_SINGLE, bp_len=NOT_APPLICABLE,
                       occupancy=NOT_APPLICABLE, field_checked=False):
    """Sample D-channel events from an exported port snapshot."""
    events = d_events_from_snapshot(snapshot)
    for path, event in events:
        fields = {
            "d_event": event,
            "d_path": path,
            "d_path_event": path * 6 + event,
            "d_traffic": traffic,
            "d_field_path": path if field_checked else NOT_APPLICABLE,
            "d_backpressure_kind": path if event in (D_EVENT_BACKPRESSURE, D_EVENT_NOREADY_CONSUME) else NOT_APPLICABLE,
            "d_backpressure_len": bp_len if event == D_EVENT_BACKPRESSURE else NOT_APPLICABLE,
            "d_capacity_occupancy": occupancy if path == PATH_ICACHECTRL and event in (D_EVENT_ACCEPT, D_EVENT_DELIVER) else NOT_APPLICABLE,
            "d_capacity_full_path": path if (path == PATH_ICACHECTRL and event == D_EVENT_REJECT_FULL) else NOT_APPLICABLE,
        }
        _sample(group, fields)
    return events


def sample_fixed_fields(group, snapshot, path, *, backpressure=False):
    """Sample a fixed-field comparison event on one exported output path.

    path is FIXED_ICACHE_A, FIXED_INSTR_UNCACHE_A or FIXED_ICACHECTRL_D.
    Call only after the exported fixed fields were actually compared at a
    handshake (ICacheCtrl D) or handshake/valid sample (ICache/InstrUncache A).
    """
    fields = {
        "fixed_path": path,
        "fixed_backpressure": 1 if backpressure else 0,
        "fixed_path_backpressure": path * 2 + (1 if backpressure else 0),
    }
    _sample(group, fields)
    return fields


def independence_from_snapshot(snapshot):
    """Classify concurrent exported path/direction activity from one snapshot."""
    active_paths = set()
    active_a = set()
    active_d = set()
    for path, prefix in A_PORT_PREFIXES.items():
        a_busy = bool(snapshot.get(prefix + "_in_a_valid", 0)) or bool(snapshot.get(prefix + "_out_a_valid", 0))
        if a_busy:
            active_a.add(path)
            active_paths.add(path)
        d_busy = bool(snapshot.get(prefix + "_out_d_valid", 0)) or bool(snapshot.get(prefix + "_in_d_valid", 0))
        if d_busy:
            active_d.add(path)
            active_paths.add(path)
    if not active_paths:
        return None
    if active_a and active_d:
        direction_mode = 2
    elif active_a:
        direction_mode = 0
    else:
        direction_mode = 1
    if len(active_paths) >= 2 and direction_mode == 2:
        concurrent_mode = 0 if len(active_paths) == 2 else 3
    elif len(active_paths) == 3 and direction_mode == 0:
        concurrent_mode = 1
    elif len(active_paths) == 3 and direction_mode == 1:
        concurrent_mode = 2
    else:
        concurrent_mode = NOT_APPLICABLE
    return {
        "active_paths": len(active_paths),
        "direction_mode": direction_mode,
        "concurrent_mode": concurrent_mode,
    }


def sample_independence(group, snapshot, *, stall_path=NOT_APPLICABLE, stall_isolated=False):
    """Sample concurrent three-path activity and optional stall-isolation event."""
    summary = independence_from_snapshot(snapshot)
    if summary is None:
        return None
    fields = {
        "indep_active_paths": summary["active_paths"] if summary["active_paths"] >= 2 else NOT_APPLICABLE,
        "indep_direction_mode": summary["direction_mode"],
        "indep_concurrent_mode": summary["concurrent_mode"],
        "indep_stall_path": stall_path,
        "indep_stall_isolated": 1 if (stall_path != NOT_APPLICABLE and stall_isolated) else NOT_APPLICABLE,
    }
    _sample(group, fields)
    return summary


def sample_capacity(group, path_dir, occupancy, event):
    """Sample one capacity-boundary event from the independent ledger.

    path_dir is CAP_ICACHE_A / CAP_ICACHECTRL_A / CAP_INSTR_UNCACHE_A /
    CAP_ICACHECTRL_D; occupancy is 0..4 from the independent input ledger;
    event is CAP_EVENT_ACCEPT / CAP_EVENT_REJECT_FULL /
    CAP_EVENT_DEQUEUE_RECOVERY / CAP_EVENT_SAME_CYCLE.
    """
    fields = {
        "cap_path_dir": path_dir,
        "cap_occupancy": occupancy,
        "cap_event": event,
        "cap_path_event": path_dir * 4 + event,
    }
    _sample(group, fields)
    return fields


def sample_aux_selftest(group, path, event):
    """Local-only sampling helper for the capture=False self-check group."""
    fields = {"aux_path": path, "aux_event": event}
    _sample(group, fields)
    return fields


__all__ = [
    "A_TRANSPORT",
    "D_TRANSPORT",
    "FIXED_FIELDS",
    "INDEPENDENCE",
    "CAPACITY",
    "AUX_SELFTEST",
    "FORMAL_GROUPS",
    "AUXILIARY_GROUPS",
    "CHECKPOINT_TRACEABILITY",
    "CHECKPOINT_SAMPLING",
    "COVERAGE_POLICY",
    "LEGAL_STIMULUS",
    "DEFERRED_CHECKPOINTS",
    "OBSERVED_PORTS",
    "validate_traceability",
    "instantiate_formal_groups",
    "instantiate_auxiliary_groups",
    "make_execution",
    "a_events_from_snapshot",
    "d_events_from_snapshot",
    "sample_a_transport",
    "sample_d_transport",
    "sample_fixed_fields",
    "sample_independence",
    "sample_capacity",
    "sample_aux_selftest",
]
