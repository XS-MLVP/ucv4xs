"""Functional coverage for the independently specified Region VSet behaviors."""

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


VSET_COVERAGE_DEF = CoverGroupDef(
    "vset",
    (
        CoverPointDef(
            "vtype_case",
            {
                "e8_m1": Bin.values("case:e8:m1"),
                "e16_m1": Bin.values("case:e16:m1"),
                "e32_m1": Bin.values("case:e32:m1"),
            },
            source="value",
            iff=Iff.equals("event", "vtype_case"),
            description=(
                "[CK-VSET-VTYPE] M-VSET-VTYPE-FIELDS: a legal e8/e16/e32,m1 "
                "vsetivli request reached its first real Region response; field correctness is checked separately"
            ),
        ),
        CoverPointDef(
            "vl_case",
            {
                "avl_le_vlmax": Bin.values("vl_case:avl_le_vlmax"),
                "rd_x0": Bin.values("vl_case:rd_x0"),
            },
            source="value",
            iff=Iff.equals("event", "vl_case"),
            description=(
                "[CK-VSET-VL-AVL] M-VSET-VL-AVL/M-VSET-VL-RD-X0: a legal AVL<=VLMAX "
                "or rd=x0 VSet request reached its first real Region response; output values are checked separately"
            ),
        ),
        CoverPointDef(
            "fixed_vlmax_case",
            {
                "same_vlmax": Bin.values("fixed_case:same_vlmax"),
                "mismatch_vlmax": Bin.values("fixed_case:mismatch_vlmax"),
            },
            source="value",
            iff=Iff.equals("event", "fixed_case"),
            description=(
                "[CK-VSET-FIXED-SAME, CK-VSET-FIXED-MISMATCH] "
                "M-VSET-FIXED-SAME/M-VSET-FIXED-MISMATCH: the second response of "
                "an equal-VLMAX or changed-VLMAX fixed request was observed; correctness is checked separately"
            ),
        ),
        CoverPointDef(
            "vtype_observation",
            {
                "valid": Bin.values("observe:vtype_valid"),
                "invalid_low": Bin.values("observe:vtype_valid_low"),
                "illegal": Bin.values("observe:vtype_illegal"),
                "field_mismatch": Bin.values("observe:vtype_field_mismatch"),
            },
            source="value",
            iff=Iff.equals("event", "vtype_observation"),
            weight=0,
            description=(
                "[CK-VSET-VTYPE] Diagnostic observed outcomes for the legal vtype "
                "responses; these bins identify failures but are not mandatory coverage"
            ),
        ),
        CoverPointDef(
            "vl_outcome",
            {
                "avl_le_vlmax_written": Bin.values("vl:avl_le_vlmax"),
                "rd_x0_no_gpr_write": Bin.values("vl:rd_x0_no_gpr_write"),
            },
            source="value",
            iff=Iff.equals("event", "vl"),
            weight=0,
            description=(
                "[CK-VSET-VL-AVL] Diagnostic observed VL writeback/rd=x0 outcomes; "
                "assertions remain authoritative and these bins are not mandatory coverage"
            ),
        ),
        CoverPointDef(
            "fixed_vlmax_outcome",
            {
                "same_preserved": Bin.values("fixed:same_preserved"),
                "mismatch_rejected": Bin.values("fixed:mismatch_rejected"),
            },
            source="value",
            iff=Iff.equals("event", "fixed"),
            weight=0,
            description=(
                "[CK-VSET-FIXED-SAME, CK-VSET-FIXED-MISMATCH] Diagnostic observed "
                "equal-VLMAX preservation or mismatch rejection; assertions remain authoritative"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "Formal bins count legal scenario reach at real Region responses; weight=0 points "
        "record observed correctness for triage. Open SC-VSET-INVALID and SC-REGION-SCHED are excluded"
    ),
)


_VALID_SAMPLES = {
    "vtype_case": {"case:e8:m1", "case:e16:m1", "case:e32:m1"},
    "vl_case": {"vl_case:avl_le_vlmax", "vl_case:rd_x0"},
    "fixed_case": {"fixed_case:same_vlmax", "fixed_case:mismatch_vlmax"},
    "vtype_observation": {
        "observe:vtype_valid",
        "observe:vtype_valid_low",
        "observe:vtype_illegal",
        "observe:vtype_field_mismatch",
    },
    "vl": {"vl:avl_le_vlmax", "vl:rd_x0_no_gpr_write"},
    "fixed": {"fixed:same_preserved", "fixed:mismatch_rejected"},
}


def make_vset_coverage(instance: str = "region.vset", *, capture: bool = True):
    """Create one coverage group; selftests disable only their local capture."""
    return VSET_COVERAGE_DEF.instantiate(instance, capture=capture)


def sample_vset_coverage(group, event: str, value: str):
    """Sample one decoded case or diagnostic observation; reject unknown buckets."""
    allowed = _VALID_SAMPLES.get(event)
    if allowed is None:
        raise ValueError(f"unknown VSet coverage event: {event!r}")
    if value not in allowed:
        raise ValueError(f"unknown {event} coverage value: {value!r}")
    return group.sample({"event": event, "value": value})
