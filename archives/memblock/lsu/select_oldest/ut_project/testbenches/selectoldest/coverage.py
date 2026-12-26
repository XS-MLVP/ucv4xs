"""Functional coverage model for SelectOldest.

SelectOldest is a pure combinational 4-way oldest selector (no clock, reset or
ready).  Every sample is taken from the same transaction snapshot used by the
independent checker after combinational settle.  This module owns only the
coverage model and its traceability metadata; it does not compare DUT outputs
and a bin hit is never treated as functional correctness evidence.

Traceability (design/verification specifications are candidate `inferred`/`open`
because the input inventory has no independent documents):

| Coverage group                 | Requirement       | Scenario            | Checkpoint       | Observation                         |
|--------------------------------|-------------------|---------------------|------------------|-------------------------------------|
| SelectOldest.valid_mask        | R-VALID-OR        | S-VALID-MASK        | C-VALID-OR       | io_in_<i>_valid[3:0], io_out_valid  |
| SelectOldest.pair_select       | R-SELECT-PAIR     | S-PAIR-SELECT       | C-PAIR           | valid mask + selected lane identity |
| SelectOldest.compare_predicate | R-COMPARE         | S-COMPARE-PRED      | C-COMPARE        | selected lane identity fields       |
| SelectOldest.tie_direction     | R-TIE             | S-TIE-RIGHT         | C-TIE            | selected lane identity fields       |
| SelectOldest.tree_winner       | R-TREE            | S-TREE-OLDEST       | C-TREE           | io_out_valid + selected lane        |
| SelectOldest.payload_propagate | R-PAYLOAD         | S-PAYLOAD-ALL/BOUND | C-PAYLOAD        | all 151 exported output bits        |
| SelectOldest.invalid_output    | R-INVALID-BITS    | S-INVALID-CYCLE     | C-INVALID-BITS   | io_out_valid=0, io_out_bits observe |
| SelectOldest.interface_comp    | R-INTERFACE       | S-INTERFACE-COMP    | C-INTERFACE      | port list + repeat/switch response  |

Deferred/open scope (not closed by coverage bins): S-OBS-EXCEPTION,
S-OBS-OTHER and S-LEGAL-DOMAIN remain gap/deferred until independent bundle and
producer contracts are supplied.  All functional coverage groups use the
default 100% goal from guide_doc/ut_coverage.md.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution


# Exact checkpoint/scenario/requirement identity kept next to the model so the
# batch checker can reconcile coverage points with the signed specifications.
GROUP_TRACEABILITY = {
    "SelectOldest.valid_mask": {
        "requirement": "R-VALID-OR",
        "scenario": "S-VALID-MASK",
        "checkpoint": "C-VALID-OR",
        "behavior_group": "G-VALID",
        "observation": "io_in_<i>_valid[3:0] and io_out_valid at combinational settle",
    },
    "SelectOldest.pair_select": {
        "requirement": "R-SELECT-PAIR",
        "scenario": "S-PAIR-SELECT",
        "checkpoint": "C-PAIR",
        "behavior_group": "G-VALID",
        "observation": "io_out_valid and io_out_bits_* selected lane identity",
    },
    "SelectOldest.compare_predicate": {
        "requirement": "R-COMPARE",
        "scenario": "S-COMPARE-PRED",
        "checkpoint": "C-COMPARE",
        "behavior_group": "G-COMPARE",
        "observation": "io_out_bits_* identity fields for A/B decision",
    },
    "SelectOldest.tie_direction": {
        "requirement": "R-TIE",
        "scenario": "S-TIE-RIGHT",
        "checkpoint": "C-TIE",
        "behavior_group": "G-COMPARE",
        "observation": "io_out_bits_* identity fields for tie direction",
    },
    "SelectOldest.tree_winner": {
        "requirement": "R-TREE",
        "scenario": "S-TREE-OLDEST",
        "checkpoint": "C-TREE",
        "behavior_group": "G-VALID",
        "observation": "io_out_valid, selected lane index and robIdx triple",
    },
    "SelectOldest.payload_propagate": {
        "requirement": "R-PAYLOAD",
        "scenario": "S-PAYLOAD-ALL/S-PAYLOAD-BOUNDARY",
        "checkpoint": "C-PAYLOAD",
        "behavior_group": "G-PAYLOAD",
        "observation": "all 151 exported io_out_bits_* bits",
    },
    "SelectOldest.invalid_output": {
        "requirement": "R-INVALID-BITS",
        "scenario": "S-INVALID-CYCLE",
        "checkpoint": "C-INVALID-BITS",
        "behavior_group": "G-INTERFACE",
        "observation": "io_out_valid=0 and io_out_bits_* observation only (open)",
    },
    "SelectOldest.interface_comp": {
        "requirement": "R-INTERFACE",
        "scenario": "S-INTERFACE-COMP",
        "checkpoint": "C-INTERFACE",
        "behavior_group": "G-INTERFACE",
        "observation": "port list, repeated same input and input switch response",
    },
}


def _desc(checkpoint, scenario, requirement, behavior_group, extra):
    return (
        f"checkpoint={checkpoint}; scenario={scenario}; requirement={requirement}; "
        f"behavior_group={behavior_group}; {extra}"
    )


# 1. G-VALID / C-VALID-OR: exhaustive 4-bit valid mask (16 masks).
VALID_MASK = CoverGroupDef(
    "SelectOldest.valid_mask",
    (
        CoverPointDef(
            "valid_mask",
            {f"mask_0x{mask:x}": Bin.values(mask) for mask in range(16)},
            description=_desc(
                "C-VALID-OR",
                "S-VALID-MASK",
                "R-VALID-OR",
                "G-VALID",
                "observe io_in_0..3_valid and io_out_valid at combinational settle; "
                "mask 0x0 is all-invalid boundary, 0xF is all-valid boundary",
            ),
        ),
    ),
)

# 2. G-VALID / C-PAIR: pairwise selection cases for (0,1) and (2,3).
PAIR_SELECT = CoverGroupDef(
    "SelectOldest.pair_select",
    (
        CoverPointDef(
            "pair_under_test",
            {"pair_01": Bin.values(0), "pair_23": Bin.values(1)},
            description=_desc(
                "C-PAIR",
                "S-PAIR-SELECT",
                "R-SELECT-PAIR",
                "G-VALID",
                "observe which fixed pair is the unique valid pair",
            ),
        ),
        CoverPointDef(
            "pair_case",
            {
                "left_only": Bin.values(0),
                "right_only": Bin.values(1),
                "both_pred_true": Bin.values(2),
                "both_pred_false": Bin.values(3),
                "both_invalid": Bin.values(4),
            },
            description=_desc(
                "C-PAIR",
                "S-PAIR-SELECT",
                "R-SELECT-PAIR",
                "G-VALID",
                "valid priority and candidate isOlder predicate outcome within the pair; "
                "left-pair all-invalid internal route is not observable and is not a bin",
            ),
        ),
        CoverPointDef(
            "unique_valid_pair",
            {
                "pair_01_unique": Bin.values(0),
                "pair_23_unique": Bin.values(1),
                "neither_valid": Bin.values(2),
            },
            description=_desc(
                "C-PAIR",
                "S-PAIR-SELECT",
                "R-SELECT-PAIR",
                "G-VALID",
                "top-level observable selection when one pair is the unique valid pair",
            ),
        ),
    ),
)

# 3. G-COMPARE / C-COMPARE: robIdx comparison predicate classes and boundaries.
COMPARE_PREDICATE = CoverGroupDef(
    "SelectOldest.compare_predicate",
    (
        CoverPointDef(
            "flag_relation",
            {"same": Bin.values(0), "diff": Bin.values(1)},
            description=_desc(
                "C-COMPARE",
                "S-COMPARE-PRED",
                "R-COMPARE",
                "G-COMPARE",
                "robIdx_flagA == robIdx_flagB versus flagA != robIdx_flagB",
            ),
        ),
        CoverPointDef(
            "value_relation",
            {"lt": Bin.values(0), "eq": Bin.values(1), "gt": Bin.values(2)},
            description=_desc(
                "C-COMPARE",
                "S-COMPARE-PRED",
                "R-COMPARE",
                "G-COMPARE",
                "robIdx_valueA <, ==, > robIdx_valueB",
            ),
        ),
        CoverPointDef(
            "is_former_pair",
            {
                "isFormer_00": Bin.values(0),
                "isFormer_01": Bin.values(1),
                "isFormer_10": Bin.values(2),
                "isFormer_11": Bin.values(3),
            },
            description=_desc(
                "C-COMPARE",
                "S-COMPARE-PRED",
                "R-COMPARE",
                "G-COMPARE",
                "robIdx_isFormerA/isFormerB combination",
            ),
        ),
        CoverPointDef(
            "value_boundary",
            {
                "v_0x00": Bin.values(0),
                "v_0x01": Bin.values(1),
                "v_0x7f": Bin.values(2),
                "v_0x80": Bin.values(3),
                "v_0xfe": Bin.values(4),
                "v_0xff": Bin.values(5),
            },
            description=_desc(
                "C-COMPARE",
                "S-COMPARE-PRED",
                "R-COMPARE",
                "G-COMPARE",
                "8-bit robIdx_value boundary samples 0x00/0x01/0x7F/0x80/0xFE/0xFF",
            ),
        ),
        CoverPointDef(
            "port_pressure_flag_diff_value_eq",
            {"regular": Bin.values(0), "flag_diff_value_eq": Bin.values(1)},
            description=_desc(
                "C-COMPARE",
                "S-COMPARE-PRED",
                "R-COMPARE",
                "G-COMPARE",
                "port-pressure sample flagA!=flagB and valueA==valueB; producer reachability gap",
            ),
        ),
    ),
)

# 4. G-COMPARE / C-TIE: tie direction for pair, cross-pair and four-way ties.
TIE_DIRECTION = CoverGroupDef(
    "SelectOldest.tie_direction",
    (
        CoverPointDef(
            "tie_case",
            {
                "pair_01_tie": Bin.values(0),
                "pair_23_tie": Bin.values(1),
                "cross_pair_tie": Bin.values(2),
                "four_way_tie": Bin.values(3),
            },
            description=_desc(
                "C-TIE",
                "S-TIE-RIGHT",
                "R-TIE",
                "G-COMPARE",
                "two-lane pair, cross-group two-lane and four-lane fully equal robIdx triple",
            ),
        ),
    ),
)

# 5. G-VALID / C-TREE: winner index and group-boundary cases.
TREE_WINNER = CoverGroupDef(
    "SelectOldest.tree_winner",
    (
        CoverPointDef(
            "winner_index",
            {
                "lane_0": Bin.values(0),
                "lane_1": Bin.values(1),
                "lane_2": Bin.values(2),
                "lane_3": Bin.values(3),
            },
            description=_desc(
                "C-TREE",
                "S-TREE-OLDEST",
                "R-TREE",
                "G-VALID",
                "winning lane index 0..3 determined by the independent selection model",
            ),
        ),
        CoverPointDef(
            "group_valid",
            {
                "left_only": Bin.values(0),
                "right_only": Bin.values(1),
                "both_valid": Bin.values(2),
                "none_valid": Bin.values(3),
            },
            description=_desc(
                "C-TREE",
                "S-TREE-OLDEST",
                "R-TREE",
                "G-VALID",
                "validity of the (0,1) and (2,3) groups and their boundary selection",
            ),
        ),
    ),
)

# 6. G-PAYLOAD / C-PAYLOAD: selected lane and per-field value classes.
# Field names match the generated DUT ports (151 exported bits total).
_PAYLOAD_1BIT_FIELDS = (
    "robIdx_flag",
    "robIdx_isFormer",
    "vaNeedExt",
    "isHyper",
    "isForVSnonLeafPTE",
)
_PAYLOAD_EXCEPTION_FIELDS = tuple(
    f"exceptionVec_{bit}" for bit in (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)
)
_PAYLOAD_8BIT_FIELDS = ("robIdx_value",)
_PAYLOAD_64BIT_FIELDS = ("vaddr", "gpaddr")


def _field_point(field_name, bins):
    return CoverPointDef(
        field_name,
        bins,
        description=_desc(
            "C-PAYLOAD",
            "S-PAYLOAD-ALL/S-PAYLOAD-BOUNDARY",
            "R-PAYLOAD",
            "G-PAYLOAD",
            f"observe io_out_bits_{field_name} against selected lane snapshot; "
            "bin records observed value class only, not checked credit",
        ),
    )


def _payload_points():
    points = [
        CoverPointDef(
            "selected_index",
            {
                "lane_0": Bin.values(0),
                "lane_1": Bin.values(1),
                "lane_2": Bin.values(2),
                "lane_3": Bin.values(3),
            },
            description=_desc(
                "C-PAYLOAD",
                "S-PAYLOAD-ALL",
                "R-PAYLOAD",
                "G-PAYLOAD",
                "winning lane whose 151 exported bits are propagated",
            ),
        ),
    ]
    for field_name in _PAYLOAD_1BIT_FIELDS + _PAYLOAD_EXCEPTION_FIELDS:
        points.append(
            _field_point(
                field_name,
                {
                    "zero": Bin.values(0),
                    "one": Bin.values(1),
                },
            )
        )
    for field_name in _PAYLOAD_8BIT_FIELDS:
        points.append(
            _field_point(
                field_name,
                {
                    "v_0x00": Bin.values(0),
                    "v_0xff": Bin.values(1),
                    "v_0x55": Bin.values(2),
                    "v_0xaa": Bin.values(3),
                },
            )
        )
    for field_name in _PAYLOAD_64BIT_FIELDS:
        points.append(
            _field_point(
                field_name,
                {
                    "all_zero": Bin.values(0),
                    "all_ones": Bin.values(1),
                    "alt_55": Bin.values(2),
                    "alt_aa": Bin.values(3),
                    "single_bit_0": Bin.values(4),
                    "single_bit_31": Bin.values(5),
                    "single_bit_63": Bin.values(6),
                },
            )
        )
    return tuple(points)


PAYLOAD_PROPAGATE = CoverGroupDef(
    "SelectOldest.payload_propagate",
    _payload_points(),
)

# 7. G-INTERFACE / C-INVALID-BITS: all-invalid output valid and bits observation.
INVALID_OUTPUT = CoverGroupDef(
    "SelectOldest.invalid_output",
    (
        CoverPointDef(
            "all_invalid_case",
            {
                "all_valid_zero": Bin.values(0),
            },
            description=_desc(
                "C-INVALID-BITS",
                "S-INVALID-CYCLE",
                "R-INVALID-BITS",
                "G-INTERFACE",
                "all four io_in_<i>_valid are zero; io_out_valid=0 is checked by OR oracle, "
                "io_out_bits semantics is open and only observed",
            ),
        ),
        CoverPointDef(
            "out_bits_relation_to_in3",
            {
                "equal_in3": Bin.values(0),
                "different_in3": Bin.values(1),
            },
            description=_desc(
                "C-INVALID-BITS",
                "S-INVALID-CYCLE",
                "R-INVALID-BITS",
                "G-INTERFACE",
                "observation-only relation between io_out_bits and io_in_3_bits; open, not checked",
            ),
        ),
    ),
)

# 8. G-INTERFACE / C-INTERFACE: pure combinational repeat and switch behavior.
INTERFACE_COMP = CoverGroupDef(
    "SelectOldest.interface_comp",
    (
        CoverPointDef(
            "repeat_same_input",
            {"single_eval": Bin.values(0), "repeated_eval": Bin.values(1)},
            description=_desc(
                "C-INTERFACE",
                "S-INTERFACE-COMP",
                "R-INTERFACE",
                "G-INTERFACE",
                "same stable input evaluated once versus repeated; observe no history hold",
            ),
        ),
        CoverPointDef(
            "input_switch",
            {"initial": Bin.values(0), "switched_to_second": Bin.values(1)},
            description=_desc(
                "C-INTERFACE",
                "S-INTERFACE-COMP",
                "R-INTERFACE",
                "G-INTERFACE",
                "switch between at least two distinct combinational input vectors",
            ),
        ),
    ),
)


FORMAL_GROUPS = (
    VALID_MASK,
    PAIR_SELECT,
    COMPARE_PREDICATE,
    TIE_DIRECTION,
    TREE_WINNER,
    PAYLOAD_PROPAGATE,
    INVALID_OUTPUT,
    INTERFACE_COMP,
)

GROUP_BY_NAME = {
    "SelectOldest.valid_mask": VALID_MASK,
    "SelectOldest.pair_select": PAIR_SELECT,
    "SelectOldest.compare_predicate": COMPARE_PREDICATE,
    "SelectOldest.tie_direction": TIE_DIRECTION,
    "SelectOldest.tree_winner": TREE_WINNER,
    "SelectOldest.payload_propagate": PAYLOAD_PROPAGATE,
    "SelectOldest.invalid_output": INVALID_OUTPUT,
    "SelectOldest.interface_comp": INTERFACE_COMP,
}


def get_formal_groups():
    """Return the formal functional coverage group definitions in stable order."""
    return FORMAL_GROUPS


__all__ = [
    "COMPARE_PREDICATE",
    "FORMAL_GROUPS",
    "GROUP_BY_NAME",
    "GROUP_TRACEABILITY",
    "INTERFACE_COMP",
    "INVALID_OUTPUT",
    "PAIR_SELECT",
    "PAYLOAD_PROPAGATE",
    "TIE_DIRECTION",
    "TREE_WINNER",
    "VALID_MASK",
    "get_formal_groups",
]


# ---------------------------------------------------------------------------
# Observation-to-coverage sampling interface
# ---------------------------------------------------------------------------
# The transaction environment captures one immutable snapshot per combinational
# sample after settle (all four lane inputs plus io_out_valid/io_out_bits).
# Coverage is sampled from that same snapshot in the same consumption path as
# the independent checker; a bin hit never replaces the comparison.
#
# Snapshot shape used by SelectOldestCoverage.sample():
#   {
#       "inputs": [{"valid": 0/1, "robIdx_flag": 0/1,
#                   "robIdx_value": 0..255, "robIdx_isFormer": 0/1,
#                   <payload field>: int, ...}, ... 4 lanes ...],
#       "out_valid": 0/1,
#       "out_bits": {<payload field>: int, ...},
#       "repeat_same_input": 0/1,   # env-derived: same vector as previous capture
#       "input_switch": 0/1,        # env-derived: vector differs from previous capture
#   }

PAYLOAD_FIELDS = (
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "exceptionVec_23",
    "exceptionVec_21",
    "exceptionVec_19",
    "exceptionVec_15",
    "exceptionVec_13",
    "exceptionVec_7",
    "exceptionVec_6",
    "exceptionVec_5",
    "exceptionVec_4",
    "exceptionVec_3",
    "vaddr",
    "vaNeedExt",
    "isHyper",
    "gpaddr",
    "isForVSnonLeafPTE",
)

# Checkpoint -> coverage group / sampling entry / comparison location.
# Deferred/open checkpoints keep their gap disposition instead of fabricating a
# bin; they are listed here so the batch reconciliation sees an explicit entry.
COVERAGE_CHECKS = {
    "C-VALID-OR": {
        "group": "SelectOldest.valid_mask",
        "sampling": "SelectOldestCoverage.sample -> valid_mask from inputs[].valid",
        "comparison": "independent OR oracle on io_out_valid in env/checker",
        "status": "implemented",
    },
    "C-PAIR": {
        "group": "SelectOldest.pair_select",
        "sampling": "SelectOldestCoverage.sample -> pair_under_test/pair_case/unique_valid_pair",
        "comparison": "independent pair selection model in env/checker",
        "status": "implemented",
    },
    "C-COMPARE": {
        "group": "SelectOldest.compare_predicate",
        "sampling": "SelectOldestCoverage.sample -> flag_relation/value_relation/is_former_pair/value_boundary",
        "comparison": "independent predicate oracle in env/checker",
        "status": "implemented",
    },
    "C-TIE": {
        "group": "SelectOldest.tie_direction",
        "sampling": "SelectOldestCoverage.sample -> tie_case when robIdx triple tie is present",
        "comparison": "independent tie-direction oracle in env/checker",
        "status": "implemented",
    },
    "C-TREE": {
        "group": "SelectOldest.tree_winner",
        "sampling": "SelectOldestCoverage.sample -> winner_index/group_valid",
        "comparison": "independent 4-way halving tree oracle in env/checker",
        "status": "implemented",
    },
    "C-PAYLOAD": {
        "group": "SelectOldest.payload_propagate",
        "sampling": "SelectOldestCoverage.sample -> selected_index and per-field value classes from out_bits",
        "comparison": "151-bit field-by-field comparison against selected lane snapshot in env/checker",
        "status": "implemented",
    },
    "C-INVALID-BITS": {
        "group": "SelectOldest.invalid_output",
        "sampling": "SelectOldestCoverage.sample -> all_valid_zero and out_bits_relation_to_in3 observation",
        "comparison": "io_out_valid=0 compared by OR oracle; io_out_bits relation is observation-only (open)",
        "status": "implemented",
    },
    "C-INTERFACE": {
        "group": "SelectOldest.interface_comp",
        "sampling": "SelectOldestCoverage.sample -> repeat_same_input/input_switch observation flags",
        "comparison": "port-list structural check and combinational response comparison in env/tests",
        "status": "implemented",
    },
    "C-OBS-EXCEPTION": {
        "group": None,
        "sampling": "not applicable: unexported exceptionVec bits have no DUT port",
        "comparison": "deferred to parent/full-bundle verification after independent bundle contract",
        "status": "deferred",
    },
    "C-OBS-OTHER": {
        "group": None,
        "sampling": "not applicable: missing complete gen type/field list",
        "comparison": "deferred to parent/full-bundle verification after complete gen contract",
        "status": "deferred",
    },
    "C-LEGAL-DOMAIN": {
        "group": None,
        "sampling": "not applicable: producer legal-domain contract is missing",
        "comparison": "deferred until upstream producer contract defines reachable domain",
        "status": "deferred",
    },
}


def _rob_idx(lane):
    return (
        int(lane.get("robIdx_flag", 0)),
        int(lane.get("robIdx_value", 0)),
        int(lane.get("robIdx_isFormer", 0)),
    )


def _valid_bits(inputs):
    return [1 if int(lane.get("valid", 0)) else 0 for lane in inputs]


def _is_older_candidate(a, b):
    """Candidate predicate used only to classify comparison coverage bins."""
    flag_a, value_a, former_a = _rob_idx(a)
    flag_b, value_b, former_b = _rob_idx(b)
    return bool(
        (flag_a ^ flag_b ^ int(value_a < value_b))
        | ((flag_a == flag_b) and (value_a == value_b) and former_a and (not former_b))
    )


def _pair_case(left, right):
    lv = 1 if int(left.get("valid", 0)) else 0
    rv = 1 if int(right.get("valid", 0)) else 0
    if lv and not rv:
        return 0  # left_only
    if rv and not lv:
        return 1  # right_only
    if lv and rv:
        return 2 if _is_older_candidate(left, right) else 3
    return 4  # both_invalid


def _value_boundary_class(value):
    mapping = {0x00: 0, 0x01: 1, 0x7F: 2, 0x80: 3, 0xFE: 4, 0xFF: 5}
    return mapping.get(int(value), -1)


def _field_class(field_name, value):
    value = int(value)
    if field_name in _PAYLOAD_8BIT_FIELDS:
        mapping = {0x00: 0, 0xFF: 1, 0x55: 2, 0xAA: 3}
        return mapping.get(value & 0xFF, -1)
    if field_name in _PAYLOAD_64BIT_FIELDS:
        mask = (1 << 64) - 1
        value &= mask
        if value == 0:
            return 0
        if value == mask:
            return 1
        if value == 0x5555555555555555:
            return 2
        if value == 0xAAAAAAAAAAAAAAAA:
            return 3
        if value == 1 << 0:
            return 4
        if value == 1 << 31:
            return 5
        if value == 1 << 63:
            return 6
        return -1
    return 1 if value else 0


def _observed_selected_index(snapshot):
    """Match output payload to an input lane to classify the observed winner."""
    out_bits = snapshot.get("out_bits") or {}
    inputs = snapshot.get("inputs") or []
    for index, lane in enumerate(inputs[:4]):
        if not int(lane.get("valid", 0)):
            continue
        if all(
            int(out_bits.get(field, -1)) == int(lane.get(field, 0))
            for field in PAYLOAD_FIELDS
        ):
            return index
    return -1


def _sample_group(group, values):
    """Call a Toffee coverage group sample with kwargs or a mapping."""
    try:
        group.sample(**values)
    except TypeError:
        group.sample(values)


class SelectOldestCoverage:
    """Instantiated formal coverage groups and snapshot sampling entry."""

    def __init__(self):
        self.groups = {
            name: definition.instantiate(name)
            for name, definition in GROUP_BY_NAME.items()
        }
        self.group_list = tuple(self.groups.values())

    def execution(self, backend):
        """Register instantiated coverage groups with one Toffee Execution."""
        return Execution(backend, coverage=list(self.group_list))

    def sample(self, snapshot):
        """Sample all applicable formal coverage points from one snapshot."""
        inputs = list(snapshot.get("inputs") or [])[:4]
        while len(inputs) < 4:
            inputs.append({})
        valid = _valid_bits(inputs)
        mask = sum(bit << index for index, bit in enumerate(valid))

        _sample_group(self.groups["SelectOldest.valid_mask"], {"valid_mask": mask})

        for pair_index, (left_i, right_i) in enumerate(((0, 1), (2, 3))):
            left = inputs[left_i]
            right = inputs[right_i]
            other = inputs[2] if pair_index == 0 else inputs[0]
            other2 = inputs[3] if pair_index == 0 else inputs[1]
            other_valid = bool(int(other.get("valid", 0)) or int(other2.get("valid", 0)))
            if other_valid:
                unique_pair = 2  # neither pair is the unique valid pair
            else:
                unique_pair = 0 if pair_index == 0 else 1
            _sample_group(
                self.groups["SelectOldest.pair_select"],
                {
                    "pair_under_test": pair_index,
                    "pair_case": _pair_case(left, right),
                    "unique_valid_pair": unique_pair,
                },
            )

        valid_indices = [index for index, bit in enumerate(valid) if bit]
        if len(valid_indices) >= 2:
            a_index, b_index = valid_indices[0], valid_indices[1]
            a, b = inputs[a_index], inputs[b_index]
            flag_a, value_a, former_a = _rob_idx(a)
            flag_b, value_b, former_b = _rob_idx(b)
            flag_relation = 0 if flag_a == flag_b else 1
            if value_a < value_b:
                value_relation = 0
            elif value_a == value_b:
                value_relation = 1
            else:
                value_relation = 2
            is_former_pair = (former_a << 1) | former_b
            pressure = 1 if (flag_relation == 1 and value_relation == 1) else 0
            for boundary_value in (value_a, value_b):
                _sample_group(
                    self.groups["SelectOldest.compare_predicate"],
                    {
                        "flag_relation": flag_relation,
                        "value_relation": value_relation,
                        "is_former_pair": is_former_pair,
                        "value_boundary": _value_boundary_class(boundary_value),
                        "port_pressure_flag_diff_value_eq": pressure,
                    },
                )

            triples = [_rob_idx(inputs[index]) for index in valid_indices]
            if all(triple == triples[0] for triple in triples):
                if len(valid_indices) == 4:
                    tie_case = 3
                elif set(valid_indices) == {0, 1}:
                    tie_case = 0
                elif set(valid_indices) == {2, 3}:
                    tie_case = 1
                else:
                    tie_case = 2
                _sample_group(
                    self.groups["SelectOldest.tie_direction"],
                    {"tie_case": tie_case},
                )

        winner = _observed_selected_index(snapshot)
        left_valid = bool(valid[0] or valid[1])
        right_valid = bool(valid[2] or valid[3])
        if left_valid and right_valid:
            group_valid = 2
        elif left_valid:
            group_valid = 0
        elif right_valid:
            group_valid = 1
        else:
            group_valid = 3
        _sample_group(
            self.groups["SelectOldest.tree_winner"],
            {"winner_index": winner, "group_valid": group_valid},
        )

        out_bits = snapshot.get("out_bits") or {}
        payload_values = {"selected_index": winner}
        for field in PAYLOAD_FIELDS:
            payload_values[field] = _field_class(field, out_bits.get(field, 0))
        _sample_group(self.groups["SelectOldest.payload_propagate"], payload_values)

        all_invalid = 0 if mask == 0 else -1
        out_equal_in3 = 1 if all(
            int(out_bits.get(field, -1)) == int(inputs[3].get(field, 0))
            for field in PAYLOAD_FIELDS
        ) else 0
        _sample_group(
            self.groups["SelectOldest.invalid_output"],
            {
                "all_invalid_case": all_invalid,
                "out_bits_relation_to_in3": out_equal_in3,
            },
        )

        _sample_group(
            self.groups["SelectOldest.interface_comp"],
            {
                "repeat_same_input": int(snapshot.get("repeat_same_input", 0)),
                "input_switch": int(snapshot.get("input_switch", 0)),
            },
        )
