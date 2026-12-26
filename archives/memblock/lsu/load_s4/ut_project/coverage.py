"""Functional coverage model for LoadUnitS4.

The DUT is a purely combinational S4 pass-through stage (no clock, reset or
state).  Coverage groups below follow the design-spec behavior families and
checkpoints; every functional bin is bound to a legal input class and a real
comparison event implemented in the environment stage.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


# 43 exported payload fields from LoadUnitS4 design spec section 2.2.
# Names are the port suffixes after "io_pipeIn_"/"io_unalignConcat_".
PAYLOAD_FIELDS = (
    "bits_entrance",
    "bits_uop_exceptionVec_23",
    "bits_uop_exceptionVec_21",
    "bits_uop_exceptionVec_19",
    "bits_uop_exceptionVec_15",
    "bits_uop_exceptionVec_13",
    "bits_uop_exceptionVec_7",
    "bits_uop_exceptionVec_6",
    "bits_uop_exceptionVec_5",
    "bits_uop_exceptionVec_4",
    "bits_uop_exceptionVec_3",
    "bits_uop_trigger",
    "bits_vaddr",
    "bits_fullva",
    "bits_mask",
    "bits_paddr",
    "bits_tlbException_vaNeedExt",
    "bits_gpaddr",
    "bits_isForVSnonLeafPTE",
    "bits_mshrId",
    "bits_replayQueueIdx",
    "bits_cause_0",
    "bits_cause_1",
    "bits_cause_2",
    "bits_cause_3",
    "bits_cause_4",
    "bits_cause_5",
    "bits_cause_6",
    "bits_cause_8",
    "bits_cause_9",
    "bits_cause_10",
    "bits_cause_11",
    "bits_specialModeReplay",
    "bits_handledByMSHR",
    "bits_tlbId",
    "bits_tlbFull",
    "bits_causeOrR",
    "bits_matchInvalid",
    "bits_shouldWakeup",
    "bits_hasException",
    "bits_headAlwaysWriteback",
    "bits_writebackDependOnTail",
    "bits_shouldRarViolation",
)

# 44 exported output ports (valid plus the 43 payload fields).
EXPORTED_PORTS = ("valid",) + PAYLOAD_FIELDS

# Task coverage convention: every declared formal functional bin is required
# (default 100% goal).  No weight, ignore or reduced-goal override is used.
# The critical valid x payload cross is represented explicitly by the
# valid_payload_independence bins (valid=0/all-ones and valid=1/all-zeros).
COVERAGE_GOAL_PERCENT = 100

# Payload value classes declared by the payload_class coverpoint.  The two
# contextual classes (distinct_swap, samecycle_a_b_a) cannot be derived from a
# single vector and are supplied explicitly by the owning scenario test.
PAYLOAD_CLASSES = (
    "all_zero",
    "all_one",
    "walking_one",
    "walking_zero",
    "distinct_swap",
    "samecycle_a_b_a",
    "port_pressure",
)


def classify_payload(payload, widths):
    """Classify one payload vector into the declared CP-PAYLOAD value classes.

    widths maps payload field name -> bit width.  Only the value-derived classes
    are returned here; contextual classes are explicit test labels.
    """
    total_bits = sum(widths.values())
    ones = 0
    all_zero = True
    all_one = True
    for name, width in widths.items():
        value = payload[name]
        ones += value.bit_count()
        if value != 0:
            all_zero = False
        if value != (1 << width) - 1:
            all_one = False
    if all_zero:
        return "all_zero"
    if all_one:
        return "all_one"
    if ones == 1:
        return "walking_one"
    if ones == total_bits - 1:
        return "walking_zero"
    return "port_pressure"


VALID_GROUP = CoverGroupDef("valid", (
    CoverPointDef(
        "valid_value",
        {"low": Bin.values(0), "high": Bin.values(1)},
        description="CP-VALID",
    ),
    CoverPointDef(
        "valid_transition",
        {"rise_0_to_1": Bin.values("0->1"), "fall_1_to_0": Bin.values("1->0")},
        description="CP-VALID",
    ),
    CoverPointDef(
        "valid_payload_independence",
        {
            "valid0_all_ones": Bin.values("valid0_all_ones"),
            "valid1_all_zeros": Bin.values("valid1_all_zeros"),
        },
        description="CP-VALID",
    ),
))


PAYLOAD_GROUP = CoverGroupDef("payload", (
    CoverPointDef(
        "payload_class",
        {
            "all_zero": Bin.values("all_zero"),
            "all_one": Bin.values("all_one"),
            "walking_one": Bin.values("walking_one"),
            "walking_zero": Bin.values("walking_zero"),
            "distinct_swap": Bin.values("distinct_swap"),
            "samecycle_a_b_a": Bin.values("samecycle_a_b_a"),
            "port_pressure": Bin.values("port_pressure"),
        },
        description="CP-PAYLOAD",
    ),
    CoverPointDef(
        "field_compared",
        {field: Bin.values(field) for field in PAYLOAD_FIELDS},
        description="CP-PAYLOAD",
    ),
))


LEGAL_GROUP = CoverGroupDef("legal", (
    CoverPointDef(
        "input_class",
        {"port_pressure": Bin.values("port_pressure")},
        description="CP-LEGAL",
    ),
))


OBS_BOUNDARY_GROUP = CoverGroupDef("obs_boundary", (
    CoverPointDef(
        "port_compared",
        {port: Bin.values(port) for port in EXPORTED_PORTS},
        description="CP-OBS-BOUNDARY",
    ),
))


# Auxiliary self-check group (capture=False): never contributes to the formal
# DUT functional coverage JSON.  It records the explicit non-bin disposition
# for checkpoints whose comparison rule is open or out of domain, so the
# coverage model itself can be self-checked without illegal stimulus.
AUX_DISPOSITION_GROUP = CoverGroupDef("coverage_selftest", (
    CoverPointDef(
        "cp_payload_valid0_disposition",
        {"open_r2_pending_owner": Bin.values("open_r2_pending_owner")},
        description="CP-PAYLOAD-VALID0",
    ),
    CoverPointDef(
        "cp_handshake_disposition",
        {"out_of_domain_no_ready_port": Bin.values("out_of_domain_no_ready_port")},
        description="CP-HANDSHAKE",
    ),
))


FORMAL_GROUPS = (
    VALID_GROUP,
    PAYLOAD_GROUP,
    LEGAL_GROUP,
    OBS_BOUNDARY_GROUP,
)


# Traceability from design checkpoints to coverage groups and open gaps.
# Deferred / out-of-domain checkpoints intentionally have no formal bin:
# no legal stimulus or independent expected exists yet, so declaring a formal
# bin would require illegal stimulus or a fabricated comparison.
CHECKPOINT_COVERAGE_MAP = {
    "CP-VALID": {
        "behavior_group": "G-VALID",
        "requirements": ("REQ-VALID",),
        "scenarios": ("S-VALID-TOGGLE", "S-VALID-INDEP"),
        "coverage_groups": ("valid",),
        "sampler": "sample_valid",
        "observation": "io_unalignConcat_valid and io_pipeIn_valid combinational comparison",
        "disposition": "active",
    },
    "CP-PAYLOAD": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ("REQ-PAYLOAD",),
        "scenarios": (
            "S-PAYLOAD-DIRECTED",
            "S-PAYLOAD-SWAP",
            "S-PAYLOAD-SAMECYCLE",
            "S-LEGAL-PORT-PRESSURE",
        ),
        "coverage_groups": ("payload",),
        "sampler": "sample_payload",
        "observation": "43 exported payload fields compared against same-cycle input snapshot",
        "disposition": "active",
    },
    "CP-PAYLOAD-VALID0": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ("REQ-PAYLOAD-VALID0",),
        "scenarios": ("S-PAYLOAD-VALID0",),
        "coverage_groups": (),
        "sampler": "sample_aux_dispositions",
        "observation": "valid=0 payload comparison rule is open (document conflict R2)",
        "disposition": "open_no_formal_bin",
    },
    "CP-LEGAL": {
        "behavior_group": "G-LEGAL",
        "requirements": ("REQ-LEGAL",),
        "scenarios": ("S-LEGAL-PORT-PRESSURE", "S-LEGAL-PRODUCER-CANDIDATE"),
        "coverage_groups": ("legal",),
        "sampler": "sample_legal",
        "observation": "port-pressure class is observable; producer-reachable domain has no independent contract",
        "disposition": "active_port_pressure_only",
    },
    "CP-HANDSHAKE": {
        "behavior_group": "G-HANDSHAKE",
        "requirements": ("REQ-HANDSHAKE",),
        "scenarios": ("S-HANDSHAKE-NO-READY",),
        "coverage_groups": (),
        "sampler": "sample_aux_dispositions",
        "observation": "generated DUT has no ready/backpressure port; NewLoadUnit integration owns it",
        "disposition": "out_of_domain_no_formal_bin",
    },
    "CP-OBS-BOUNDARY": {
        "behavior_group": "G-OBS-BOUNDARY",
        "requirements": ("REQ-OBS-BOUNDARY",),
        "scenarios": ("S-OBS-EXPORT-MAP", "S-OBS-UNEXPORTED"),
        "coverage_groups": ("obs_boundary",),
        "sampler": "sample_obs_boundary",
        "observation": "44 exported ports are observable; unexported LoadStageIO fields have no path",
        "disposition": "active_exported_only",
    },
}


# Formal group instance names used by the transaction monitor in the
# environment stage.  One consumer path performs comparison and sample().
FORMAL_GROUP_INSTANCES = {
    "valid": "LoadUnitS4.valid",
    "payload": "LoadUnitS4.payload",
    "legal": "LoadUnitS4.legal",
    "obs_boundary": "LoadUnitS4.obs_boundary",
}


def _sample_group(group, values):
    """Sample one covergroup instance with a field-name -> value mapping."""
    return group.sample(values)


class LoadUnitS4Coverage:
    """Sampling interface bound to one set of LoadUnitS4 covergroup instances.

    The environment monitor owns this object and calls the sample_* methods in
    the same consumption path that performs the independent field comparison,
    so bins only count actually observed and compared samples.
    """

    def __init__(self):
        self.valid = VALID_GROUP.instantiate(FORMAL_GROUP_INSTANCES["valid"])
        self.payload = PAYLOAD_GROUP.instantiate(FORMAL_GROUP_INSTANCES["payload"])
        self.legal = LEGAL_GROUP.instantiate(FORMAL_GROUP_INSTANCES["legal"])
        self.obs_boundary = OBS_BOUNDARY_GROUP.instantiate(FORMAL_GROUP_INSTANCES["obs_boundary"])
        self.aux = AUX_DISPOSITION_GROUP.instantiate("LoadUnitS4.coverage_selftest", capture=False)

    @property
    def formal_groups(self):
        """Return formal coverage group instances registered with Execution."""
        return (self.valid, self.payload, self.legal, self.obs_boundary)

    def sample_valid(self, valid_value, transition=None, independence=None):
        """CP-VALID: sample a compared valid observation (S-VALID-*).

        Toffee requires every point of a group in one sample mapping.  Values
        that are not applicable for this event are passed as None and count as
        unmatched for that point (they never hit a declared bin).
        """
        values = {
            "valid_value": int(valid_value),
            "valid_transition": transition,
            "valid_payload_independence": independence,
        }
        return _sample_group(self.valid, values)

    def sample_payload(self, payload_class, compared_fields):
        """CP-PAYLOAD: sample compared payload field events with their class.

        Every sample mapping must carry all points of the group, so each
        actually compared field event records both the payload class and the
        field identity.  Only fields returned as compared by the checker may be
        passed here.
        """
        result = None
        for field in compared_fields:
            result = _sample_group(self.payload, {
                "payload_class": payload_class,
                "field_compared": field,
            })
        return result

    def sample_legal(self, input_class):
        """CP-LEGAL: sample the active port-pressure classification."""
        return _sample_group(self.legal, {"input_class": input_class})

    def sample_obs_boundary(self, compared_ports):
        """CP-OBS-BOUNDARY: sample each actually compared exported port."""
        for port in compared_ports:
            _sample_group(self.obs_boundary, {"port_compared": port})

    def sample_aux_dispositions(self):
        """Auxiliary capture=False self-check of explicit gap dispositions."""
        _sample_group(self.aux, {
            "cp_payload_valid0_disposition": "open_r2_pending_owner",
            "cp_handshake_disposition": "out_of_domain_no_ready_port",
        })


def validate_coverage_model():
    """Return a structural consistency summary for the coverage model.

    This is an authoring/self-check helper only: it proves the model bookkeeping
    is complete and internally consistent, not that any DUT behavior passed.
    """
    if len(PAYLOAD_FIELDS) != 43 or len(set(PAYLOAD_FIELDS)) != 43:
        raise AssertionError("LoadUnitS4 payload field list must contain 43 unique fields")
    if len(EXPORTED_PORTS) != 44 or len(set(EXPORTED_PORTS)) != 44:
        raise AssertionError("LoadUnitS4 exported port list must contain 44 unique ports")
    expected_checkpoints = {
        "CP-VALID",
        "CP-PAYLOAD",
        "CP-PAYLOAD-VALID0",
        "CP-LEGAL",
        "CP-HANDSHAKE",
        "CP-OBS-BOUNDARY",
    }
    if set(CHECKPOINT_COVERAGE_MAP) != expected_checkpoints:
        raise AssertionError("checkpoint coverage map does not match design checkpoints")
    sampler_names = {name for name in dir(LoadUnitS4Coverage) if name.startswith("sample_")}
    for checkpoint, entry in CHECKPOINT_COVERAGE_MAP.items():
        if not entry.get("disposition"):
            raise AssertionError(f"{checkpoint} lacks a coverage disposition")
        if entry.get("sampler") not in sampler_names:
            raise AssertionError(f"{checkpoint} sampler {entry.get('sampler')} is not implemented")
    if set(FORMAL_GROUP_INSTANCES) != {"valid", "payload", "legal", "obs_boundary"}:
        raise AssertionError("formal group instance names are inconsistent")
    if len(FORMAL_GROUPS) != 4:
        raise AssertionError("expected four formal functional coverage groups")
    return {
        "payload_fields": len(PAYLOAD_FIELDS),
        "exported_ports": len(EXPORTED_PORTS),
        "formal_groups": len(FORMAL_GROUPS),
        "checkpoints": len(CHECKPOINT_COVERAGE_MAP),
    }
