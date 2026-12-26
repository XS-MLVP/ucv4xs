"""Functional coverage model for DCacheEccDetect_160.

Formal coverage groups (default capture=True) correspond one-to-one to the four
design behavior groups in docs/spec/design/DCacheEccDetect_160.md:

* G-VALID-GATE       -> valid_gate
* G-COMB-STATELESS   -> comb_stateless
* G-SECDED-CLASS     -> secded_class
* G-MASK-MAP         -> mask_map

Each group description carries the exact requirement, checkpoint and scenario
IDs from the design and verification specifications so the group definitions,
scenarios and checkpoints stay traceable.  The observation objects are the
actual DUT ports io_valid, io_encoded[42:0], io_errorMask[35:0],
io_correctable and io_uncorrectable sampled together after the combinational
inputs settle.  This file only defines coverage buckets and sampling helpers;
it never acts as the independent correctness oracle and a hit bin is not a
verification PASS.

Auxiliary self-check groups use capture=False and are sampled only by
run_self_checks(); they check the coverage bookkeeping (ID traceability,
candidate column map consistency and local bucket derivation) and must not be
confused with formal functional coverage.

Out-of-domain scenarios S-OBS-ERRORMASK and S-PARITY-POS are intentionally not
modelled as formal groups: the provided LoadPipe snapshot does not connect
io_errorMask and the DUT does not export per-parity-bit error positions.  They
remain documented as out-of-domain in the verification specification.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef

DUT = "DCacheEccDetect_160"
DATA_BITS = 36
ENCODED_BITS = 43
OVERALL_BIT = 42

# Candidate SECDED column map inferred from the specification (basis: inferred).
# Data bit i (encoded[i], i=0..35) has column DATA_COLUMNS[i]; Hamming parity
# bits encoded[36..41] have columns PARITY_COLUMNS[0..5]; encoded[42] has no
# syndrome column and only contributes to total parity.
DATA_COLUMNS = (
    3, 5, 6, 7,
    9, 10, 11, 12, 13, 14, 15,
    17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
    33, 34, 35, 36, 37, 38, 39, 40, 41, 42,
)
PARITY_COLUMNS = (1, 2, 4, 8, 16, 32)

assert len(DATA_COLUMNS) == DATA_BITS
assert len(set(DATA_COLUMNS)) == DATA_BITS
assert not (set(DATA_COLUMNS) & set(PARITY_COLUMNS))

# Input/stimulus behavior classes shared by the formal groups.
CLASS_NO_ERROR = 0
CLASS_SBE_DATA = 1
CLASS_SBE_PARITY = 2
CLASS_SBE_OVERALL = 3
CLASS_DBE = 4
CLASS_MULTI_UNDETECTED = 5
CLASS_MULTI_MISCORRECT = 6
CLASS_NAMES = {
    CLASS_NO_ERROR: "no_error",
    CLASS_SBE_DATA: "sbe_data",
    CLASS_SBE_PARITY: "sbe_parity",
    CLASS_SBE_OVERALL: "sbe_overall",
    CLASS_DBE: "dbe_uncorrectable",
    CLASS_MULTI_UNDETECTED: "multi_undetected",
    CLASS_MULTI_MISCORRECT: "multi_miscorrect",
}

# Observed result-domain buckets derived from the three actual output ports.
OUTCOME_GATED_ZERO = 0
OUTCOME_NO_FLAGS = 1
OUTCOME_CORR_DATA_MASK = 2
OUTCOME_CORR_ZERO_MASK = 3
OUTCOME_UNCORRECTABLE = 4

# Mask context buckets for G-MASK-MAP.
MASK_CTX_GATED = 0
MASK_CTX_NOERR = 1
MASK_CTX_DBE = 2
MASK_CTX_CORR_DATA = 3
MASK_CTX_CORR_PARITY = 4
MASK_CTX_CORR_ZERO = 5
MASK_CTX_CORR_OUT_OF_RANGE = 6

# Traceability table kept as data as well as in group/coverpoint descriptions.
FORMAL_GROUP_TRACEABILITY = {
    "valid_gate": {
        "behavior_group": "G-VALID-GATE",
        "requirements": ["REQ-VALID-GATE"],
        "checkpoints": ["C-VALID-GATE"],
        "scenarios": ["S-VALID-GATE"],
        "observation": (
            "io_valid=0 forces io_errorMask/io_correctable/io_uncorrectable to zero "
            "for every encoded class; io_valid=1 enables the decode result"
        ),
    },
    "comb_stateless": {
        "behavior_group": "G-COMB-STATELESS",
        "requirements": ["REQ-COMB-STATELESS"],
        "checkpoints": ["C-COMB-STATELESS"],
        "scenarios": ["S-COMB-STATELESS"],
        "observation": (
            "repeated evaluation of the same io_valid/io_encoded returns identical "
            "three outputs and input-sequence switches leave no residual; port list "
            "has no clk/rst/ready"
        ),
    },
    "secded_class": {
        "behavior_group": "G-SECDED-CLASS",
        "requirements": [
            "REQ-NOERR",
            "REQ-SBE-DATA",
            "REQ-SBE-PARITY",
            "REQ-SBE-OVERALL",
            "REQ-DBE",
            "REQ-UNDETECTED",
            "REQ-MISCORRECT",
        ],
        "checkpoints": [
            "C-NOERR",
            "C-SBE-DATA",
            "C-SBE-PARITY",
            "C-SBE-OVERALL",
            "C-DBE",
            "C-UNDETECTED",
            "C-MISCORRECT",
        ],
        "scenarios": [
            "S-NOERR",
            "S-SBE-DATA",
            "S-SBE-PARITY",
            "S-SBE-OVERALL",
            "S-DBE",
            "S-UNDETECTED",
            "S-MISCORRECT",
        ],
        "observation": (
            "io_valid/io_encoded classification and the same-cycle three-output "
            "result domain: no-error, data/parity/overall single-bit correctable, "
            "double-bit uncorrectable, multi-bit undetected and multi-bit miscorrect"
        ),
    },
    "mask_map": {
        "behavior_group": "G-MASK-MAP",
        "requirements": ["REQ-MASK-MAP"],
        "checkpoints": ["C-MASK-MAP"],
        "scenarios": ["S-MASK-MAP"],
        "observation": (
            "36-bit io_errorMask sampled together with io_correctable, "
            "io_uncorrectable and the encoded syndrome: one-hot at data bit i only "
            "for correctable syndrome col(i), zero otherwise"
        ),
    },
}

OUT_OF_DOMAIN_SCENARIOS = {
    "S-OBS-ERRORMASK": (
        "OBS-ERRORMASK: LoadPipe snapshot does not connect io_errorMask; "
        "upper-level wiring and tag bit-order contract are out of this DUT domain"
    ),
    "S-PARITY-POS": (
        "OBS-PARITY-POS: per-parity-bit error position is not exported; "
        "diagnostic position contract is out of this DUT observation domain"
    ),
}


def _trace_description(group_key: str) -> str:
    item = FORMAL_GROUP_TRACEABILITY[group_key]
    return (
        f"{item['behavior_group']} | requirements={','.join(item['requirements'])} | "
        f"checkpoints={','.join(item['checkpoints'])} | "
        f"scenarios={','.join(item['scenarios'])} | observation: {item['observation']}"
    )


def _parity(value: int) -> int:
    return value.bit_count() & 1


def _syndrome(encoded: int) -> int:
    """Candidate SECDED syndrome used only for coverage bucketing."""
    syndrome = 0
    for index, column in enumerate(DATA_COLUMNS):
        if (encoded >> index) & 1:
            syndrome ^= column
    for index in range(6):
        if (encoded >> (DATA_BITS + index)) & 1:
            syndrome ^= PARITY_COLUMNS[index]
    return syndrome


def _syndrome_class(syndrome: int) -> int:
    if syndrome == 0:
        return 0
    if syndrome in PARITY_COLUMNS:
        return 1
    if syndrome in DATA_COLUMNS:
        return 2
    return 3


def _error_weight(error_vector: int | None) -> int:
    return error_vector.bit_count() if error_vector is not None else -1


def _single_error_bit(error_vector: int | None) -> int | None:
    if error_vector is None or error_vector.bit_count() != 1:
        return None
    return error_vector.bit_length() - 1


def _classify(error_vector: int | None, encoded: int) -> int:
    """Bucket a stimulus into a behavior class from its error vector/encoded."""
    weight = _error_weight(error_vector)
    if weight >= 0:
        if weight == 0:
            return CLASS_NO_ERROR
        if weight == 1:
            bit = _single_error_bit(error_vector)
            assert bit is not None
            if bit < DATA_BITS:
                return CLASS_SBE_DATA
            if bit < OVERALL_BIT:
                return CLASS_SBE_PARITY
            return CLASS_SBE_OVERALL
        if weight == 2:
            return CLASS_DBE
        p = _parity(encoded)
        s = _syndrome(encoded)
        if p == 0 and s == 0:
            return CLASS_MULTI_UNDETECTED
        if p == 1:
            return CLASS_MULTI_MISCORRECT
        return CLASS_DBE  # P=0, S!=0 uncorrectable result domain

    p = _parity(encoded)
    s = _syndrome(encoded)
    if p == 0 and s == 0:
        return CLASS_NO_ERROR
    if p == 0:
        return CLASS_DBE
    if s == 0:
        return CLASS_SBE_OVERALL
    if s in PARITY_COLUMNS:
        return CLASS_SBE_PARITY
    if s in DATA_COLUMNS:
        return CLASS_SBE_DATA
    return CLASS_MULTI_MISCORRECT


def _observed_outcome(valid: int, correctable: int, uncorrectable: int,
                      error_mask: int) -> int:
    if valid == 0:
        if correctable == 0 and uncorrectable == 0 and error_mask == 0:
            return OUTCOME_GATED_ZERO
        return 5
    if correctable == 0 and uncorrectable == 0 and error_mask == 0:
        return OUTCOME_NO_FLAGS
    if correctable == 1 and uncorrectable == 0:
        if error_mask != 0 and (error_mask & (error_mask - 1)) == 0:
            return OUTCOME_CORR_DATA_MASK
        if error_mask == 0:
            return OUTCOME_CORR_ZERO_MASK
        return 5
    if correctable == 0 and uncorrectable == 1 and error_mask == 0:
        return OUTCOME_UNCORRECTABLE
    return 5


def _mask_kind(error_mask: int) -> int:
    """0=zero, 1..36=one-hot bit 0..35, 37=illegal multi-hot."""
    if error_mask == 0:
        return 0
    if (error_mask & (error_mask - 1)) == 0:
        return error_mask.bit_length()
    return 37


def _mask_context(valid: int, correctable: int, uncorrectable: int,
                  syndrome: int) -> int:
    if valid == 0:
        return MASK_CTX_GATED
    if correctable == 0 and uncorrectable == 0:
        return MASK_CTX_NOERR
    if correctable == 0 and uncorrectable == 1:
        return MASK_CTX_DBE
    if correctable == 1 and uncorrectable == 0:
        if syndrome == 0:
            return MASK_CTX_CORR_ZERO
        if syndrome in PARITY_COLUMNS:
            return MASK_CTX_CORR_PARITY
        if syndrome in DATA_COLUMNS:
            return MASK_CTX_CORR_DATA
        return MASK_CTX_CORR_OUT_OF_RANGE
    return 7


def _mask_alignment(valid: int, correctable: int, syndrome: int,
                    error_mask: int) -> int:
    """0..35 when data-column syndrome maps to the matching one-hot bit; 37=na."""
    if valid == 1 and correctable == 1 and syndrome in DATA_COLUMNS:
        index = DATA_COLUMNS.index(syndrome)
        if error_mask == (1 << index):
            return index
        return 36  # mismatch: deliberately has no bin
    return 37


def _mask_clear_context(valid: int, correctable: int, uncorrectable: int,
                        syndrome: int, error_mask: int) -> int:
    """0..5 for clear contexts where mask must be zero; 6=not-applicable."""
    if error_mask != 0:
        return 6
    if valid == 0:
        return 0
    if correctable == 0 and uncorrectable == 0:
        return 1
    if correctable == 0 and uncorrectable == 1:
        return 2
    if correctable == 1 and syndrome in PARITY_COLUMNS:
        return 3
    if correctable == 1 and syndrome == 0:
        return 4
    if correctable == 1 and syndrome >= 43:
        return 5
    return 6


def _data_pattern(encoded: int) -> int:
    data = encoded & ((1 << DATA_BITS) - 1)
    if data == 0:
        return 0
    if data == (1 << DATA_BITS) - 1:
        return 1
    return 2


def _dbe_pair_id(error_vector: int | None) -> int:
    # 0 is the not-applicable sentinel; real pairs have a < b so id >= 1.
    if error_vector is None or error_vector.bit_count() != 2:
        return 0
    bits = [i for i in range(ENCODED_BITS) if (error_vector >> i) & 1]
    return bits[0] * ENCODED_BITS + bits[1]


def _input_class_bins() -> dict[str, Bin]:
    return {name: Bin.values(code) for code, name in CLASS_NAMES.items()}


def _valid_class_bins() -> dict[str, Bin]:
    bins: dict[str, Bin] = {}
    for valid in (0, 1):
        for code, name in CLASS_NAMES.items():
            bins[f"v{valid}_{name}"] = Bin.values(valid * 7 + code)
    return bins


def _sequence_transition_bins() -> dict[str, Bin]:
    bins: dict[str, Bin] = {}
    for prev in range(7):
        for cur in range(7):
            bins[f"{CLASS_NAMES[prev]}_to_{CLASS_NAMES[cur]}"] = Bin.values(prev * 7 + cur)
    return bins


def _data_bit_bins() -> dict[str, Bin]:
    bins = {f"bit_{i}": Bin.values(i) for i in range(DATA_BITS)}
    bins["na"] = Bin.values(DATA_BITS)
    return bins


def _mask_bit_bins() -> dict[str, Bin]:
    bins = {f"bit_{i}": Bin.values(i) for i in range(DATA_BITS)}
    bins["zero"] = Bin.values(DATA_BITS)
    return bins


def _mask_kind_bins() -> dict[str, Bin]:
    bins = {"zero": Bin.values(0)}
    for i in range(DATA_BITS):
        bins[f"onehot_bit_{i}"] = Bin.values(i + 1)
    return bins


def _parity_bit_bins() -> dict[str, Bin]:
    bins = {f"parity_{i}": Bin.values(i) for i in range(6)}
    bins["na"] = Bin.values(6)
    return bins


def _dbe_pair_bins() -> dict[str, Bin]:
    bins: dict[str, Bin] = {"na": Bin.values(0)}
    for a in range(ENCODED_BITS):
        for b in range(a + 1, ENCODED_BITS):
            bins[f"pair_{a}_{b}"] = Bin.values(a * ENCODED_BITS + b)
    return bins


def _mask_alignment_bins() -> dict[str, Bin]:
    bins = {f"data_bit_{i}": Bin.values(i) for i in range(DATA_BITS)}
    bins["na"] = Bin.values(37)
    return bins


def _mask_clear_context_bins() -> dict[str, Bin]:
    return {
        "gated_valid0": Bin.values(0),
        "no_error_or_undetected": Bin.values(1),
        "dbe_uncorrectable": Bin.values(2),
        "correctable_parity_col": Bin.values(3),
        "correctable_zero_syndrome": Bin.values(4),
        "correctable_out_of_range": Bin.values(5),
        "na": Bin.values(6),
    }


# ---------------------------------------------------------------------------
# Formal functional coverage groups (capture=True by default)
# ---------------------------------------------------------------------------

VALID_GATE_GROUP = CoverGroupDef(
    "valid_gate",
    (
        CoverPointDef(
            "valid",
            {"gated": Bin.values(0), "enabled": Bin.values(1)},
            description="C-VALID-GATE: io_valid gating level observed on the DUT",
        ),
        CoverPointDef(
            "input_class",
            _input_class_bins(),
            description="C-VALID-GATE: encoded stimulus class under gating",
        ),
        CoverPointDef(
            "valid_x_input_class",
            _valid_class_bins(),
            description="C-VALID-GATE cross: every encoded class under io_valid=0 and io_valid=1",
        ),
        CoverPointDef(
            "gated_zero",
            {"all_zero": Bin.values(1)},
            description="C-VALID-GATE: io_valid=0 observed with all three outputs zero",
        ),
    ),
    description=_trace_description("valid_gate"),
)

COMB_STATELESS_GROUP = CoverGroupDef(
    "comb_stateless",
    (
        CoverPointDef(
            "repeat_consistent",
            {"consistent": Bin.values(1)},
            description="C-COMB-STATELESS: repeated evaluation of the same input returns identical outputs",
        ),
        CoverPointDef(
            "sequence_transition",
            _sequence_transition_bins(),
            description="C-COMB-STATELESS: input-sequence class switches leaving no cross-evaluation residual",
        ),
        CoverPointDef(
            "sequence_switched",
            {"switched": Bin.values(1)},
            description="C-COMB-STATELESS: observed a real switch to a different encoded class",
        ),
        CoverPointDef(
            "port_audit",
            {"no_clk_rst_handshake": Bin.values(1)},
            description="C-COMB-STATELESS: port list confirms no clk/rst/ready handshake ports",
        ),
    ),
    description=_trace_description("comb_stateless"),
)

SECDED_CLASS_GROUP = CoverGroupDef(
    "secded_class",
    (
        CoverPointDef(
            "scenario_class",
            _input_class_bins(),
            description=(
                "C-NOERR,C-SBE-DATA,C-SBE-PARITY,C-SBE-OVERALL,C-DBE,"
                "C-UNDETECTED,C-MISCORRECT: behavior-class domain from stimulus"
            ),
        ),
        CoverPointDef(
            "observed_outcome",
            {
                "gated_zero": Bin.values(OUTCOME_GATED_ZERO),
                "no_flags_no_mask": Bin.values(OUTCOME_NO_FLAGS),
                "correctable_data_mask": Bin.values(OUTCOME_CORR_DATA_MASK),
                "correctable_zero_mask": Bin.values(OUTCOME_CORR_ZERO_MASK),
                "uncorrectable": Bin.values(OUTCOME_UNCORRECTABLE),
            },
            description=(
                "C-NOERR,C-SBE-DATA,C-SBE-PARITY,C-SBE-OVERALL,C-DBE,"
                "C-UNDETECTED,C-MISCORRECT: result domain from actual three outputs"
            ),
        ),
        CoverPointDef(
            "syndrome_class",
            {
                "zero": Bin.values(0),
                "parity_col": Bin.values(1),
                "data_col": Bin.values(2),
                "out_of_range_43_63": Bin.values(3),
            },
            description="C-MISCORRECT,C-MASK-MAP: encoded syndrome category observed",
        ),
        CoverPointDef(
            "data_bit",
            _data_bit_bins(),
            description="C-SBE-DATA: all 36 data-bit single-error positions",
        ),
        CoverPointDef(
            "observed_mask_bit",
            _mask_bit_bins(),
            description="C-SBE-DATA,C-MASK-MAP: actual io_errorMask one-hot bit or zero",
        ),
        CoverPointDef(
            "parity_bit",
            _parity_bit_bins(),
            description="C-SBE-PARITY: all 6 Hamming parity-bit single-error positions",
        ),
        CoverPointDef(
            "overall_bit",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-SBE-OVERALL: encoded[42] overall-parity single-error stimulus",
        ),
        CoverPointDef(
            "dbe_pair",
            _dbe_pair_bins(),
            description="C-DBE: all 903 unordered two-bit error pairs (43 choose 2)",
        ),
        CoverPointDef(
            "data_pattern",
            {
                "zero": Bin.values(0),
                "all_ones": Bin.values(1),
                "mixed": Bin.values(2),
            },
            description="C-NOERR: encoded data pattern variety for generated codewords",
        ),
    ),
    description=_trace_description("secded_class"),
)

MASK_MAP_GROUP = CoverGroupDef(
    "mask_map",
    (
        CoverPointDef(
            "observed_mask_kind",
            _mask_kind_bins(),
            description="C-MASK-MAP: actual 36-bit io_errorMask zero or one-hot bit position",
        ),
        CoverPointDef(
            "mask_context",
            {
                "gated_valid0": Bin.values(MASK_CTX_GATED),
                "no_error_or_undetected": Bin.values(MASK_CTX_NOERR),
                "dbe_uncorrectable": Bin.values(MASK_CTX_DBE),
                "correctable_data_col": Bin.values(MASK_CTX_CORR_DATA),
                "correctable_parity_col": Bin.values(MASK_CTX_CORR_PARITY),
                "correctable_zero_syndrome": Bin.values(MASK_CTX_CORR_ZERO),
                "correctable_out_of_range": Bin.values(MASK_CTX_CORR_OUT_OF_RANGE),
            },
            description="C-MASK-MAP: result contexts paired with mask clear/one-hot rules",
        ),
        CoverPointDef(
            "mask_alignment",
            _mask_alignment_bins(),
            description="C-MASK-MAP: data-column syndrome col(i) observed with exact errorMask=1<<i",
        ),
        CoverPointDef(
            "mask_clear_context",
            _mask_clear_context_bins(),
            description="C-MASK-MAP: zero-mask rule observed in every non-data-mask context",
        ),
    ),
    description=_trace_description("mask_map"),
)

FORMAL_GROUPS = {
    "valid_gate": VALID_GATE_GROUP,
    "comb_stateless": COMB_STATELESS_GROUP,
    "secded_class": SECDED_CLASS_GROUP,
    "mask_map": MASK_MAP_GROUP,
}

# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False: never counted as formal coverage)
# ---------------------------------------------------------------------------

COVERAGE_SELFCHECK_GROUP = CoverGroupDef(
    "coverage_selfcheck",
    (
        CoverPointDef(
            "traceability_ids",
            {"all_mapped": Bin.values(1)},
            description="AUX-SELFCHECK: design/verification IDs and out-of-domain scenarios reconciled",
        ),
        CoverPointDef(
            "candidate_column_map",
            {"consistent": Bin.values(1)},
            description="AUX-SELFCHECK: 36 data columns, 6 parity columns and syndrome arithmetic consistent",
        ),
        CoverPointDef(
            "classifier_branches",
            {"all_ok": Bin.values(1)},
            description="AUX-SELFCHECK: local bucket derivation covers every declared class",
        ),
        CoverPointDef(
            "mask_buckets",
            {"all_ok": Bin.values(1)},
            description="AUX-SELFCHECK: mask kind/alignment/clear-context bucket derivation consistent",
        ),
    ),
    description=(
        "Auxiliary coverage bookkeeping self-check; capture=False; not a DUT "
        "functional coverage group and not verification credit"
    ),
)


def _sample_group(group: Any, fields: Mapping[str, Any]) -> Any:
    """Call the runtime group sample(sample_mapping) API with one mapping."""
    method = getattr(group, "sample", None)
    if method is None:
        raise AttributeError("coverage group runtime has no sample() method")
    return method(dict(fields))


@dataclass(frozen=True)
class CoverageSnapshot:
    """One real combinational observation used for functional coverage."""

    valid: int
    encoded: int
    error_mask: int
    correctable: int
    uncorrectable: int
    error_vector: int | None = None
    repeat_match: bool | None = None
    prev_class: int | None = None
    port_audit_ok: bool | None = None


def _get_field(observation: Any, name: str, default: Any = None) -> Any:
    if isinstance(observation, Mapping):
        return observation.get(name, default)
    return getattr(observation, name, default)


class CoverageSampler:
    """Formal functional coverage sampler for real DUT observations.

    The environment/checker calls sample() in the same consumer path that
    compares a captured snapshot against the independent model.  No internal
    DUT signal is read here; only the five exported ports and stimulus metadata
    (error vector used to build io_encoded) are used for bucketing.
    """

    def __init__(self, prefix: str = DUT):
        self.prefix = prefix
        self.groups = {
            name: definition.instantiate(f"{prefix}.{name}")
            for name, definition in FORMAL_GROUPS.items()
        }
        self.selfcheck_group = COVERAGE_SELFCHECK_GROUP.instantiate(
            f"{prefix}.coverage_selfcheck", capture=False
        )
        self._previous_class: int | None = None
        self._outputs_by_input: dict[tuple[int, int], tuple[int, int, int]] = {}

    def _derived(self, observation: Any) -> dict[str, Any]:
        valid = int(_get_field(observation, "valid", 0))
        encoded = int(_get_field(observation, "encoded", 0))
        error_mask = int(_get_field(observation, "error_mask", 0))
        correctable = int(_get_field(observation, "correctable", 0))
        uncorrectable = int(_get_field(observation, "uncorrectable", 0))
        error_vector = _get_field(observation, "error_vector", None)
        if error_vector is not None:
            error_vector = int(error_vector)

        stimulus_class = _classify(error_vector, encoded)
        syndrome = _syndrome(encoded)
        syndrome_class = _syndrome_class(syndrome)
        outcome = _observed_outcome(valid, correctable, uncorrectable, error_mask)

        single_bit = _single_error_bit(error_vector)
        if single_bit is not None and single_bit < DATA_BITS:
            data_bit = single_bit
        else:
            data_bit = DATA_BITS
        if single_bit is not None and DATA_BITS <= single_bit < OVERALL_BIT:
            parity_bit = single_bit - DATA_BITS
        else:
            parity_bit = 6
        overall_bit = 1 if (single_bit is not None and single_bit == OVERALL_BIT) else 0
        dbe_pair_id = _dbe_pair_id(error_vector)

        input_key = (valid, encoded)
        outputs = (error_mask, correctable, uncorrectable)
        auto_repeat: bool | None = None
        if input_key in self._outputs_by_input:
            auto_repeat = self._outputs_by_input[input_key] == outputs
        self._outputs_by_input[input_key] = outputs

        repeat_match = _get_field(observation, "repeat_match", None)
        if repeat_match is None:
            repeat_match = auto_repeat
        repeat_consistent = 1 if repeat_match is True else 0

        prev_class = _get_field(observation, "prev_class", None)
        if prev_class is None:
            prev_class = self._previous_class
        sequence_transition = -1 if prev_class is None else int(prev_class) * 7 + stimulus_class
        sequence_switched = (
            1 if prev_class is not None and int(prev_class) != stimulus_class else 0
        )
        self._previous_class = stimulus_class

        port_audit_ok = _get_field(observation, "port_audit_ok", None)
        port_audit = 1 if port_audit_ok else 0

        gated_zero = (
            1
            if valid == 0 and error_mask == 0 and correctable == 0 and uncorrectable == 0
            else 0
        )
        return {
            "valid": valid,
            "encoded": encoded,
            "error_mask": error_mask,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "stimulus_class": stimulus_class,
            "syndrome": syndrome,
            "syndrome_class": syndrome_class,
            "outcome": outcome,
            "data_bit": data_bit,
            "observed_mask_bit": (
                36
                if error_mask == 0
                else (
                    error_mask.bit_length() - 1
                    if (error_mask & (error_mask - 1)) == 0
                    else 37
                )
            ),
            "parity_bit": parity_bit,
            "overall_bit": overall_bit,
            "dbe_pair_id": dbe_pair_id,
            "data_pattern": _data_pattern(encoded),
            "valid_x_input_class": valid * 7 + stimulus_class,
            "gated_zero": gated_zero,
            "repeat_consistent": repeat_consistent,
            "sequence_transition": sequence_transition,
            "sequence_switched": sequence_switched,
            "port_audit": port_audit,
            "mask_kind": _mask_kind(error_mask),
            "mask_context": _mask_context(valid, correctable, uncorrectable, syndrome),
            "mask_alignment": _mask_alignment(valid, correctable, syndrome, error_mask),
            "mask_clear_context": _mask_clear_context(
                valid, correctable, uncorrectable, syndrome, error_mask
            ),
        }

    def sample(self, observation: Any) -> dict[str, Any]:
        d = self._derived(observation)
        _sample_group(self.groups["valid_gate"], {
            "valid": d["valid"],
            "input_class": d["stimulus_class"],
            "valid_x_input_class": d["valid_x_input_class"],
            "gated_zero": d["gated_zero"],
        })
        _sample_group(self.groups["comb_stateless"], {
            "repeat_consistent": d["repeat_consistent"],
            "sequence_transition": d["sequence_transition"],
            "sequence_switched": d["sequence_switched"],
            "port_audit": d["port_audit"],
        })
        _sample_group(self.groups["secded_class"], {
            "scenario_class": d["stimulus_class"],
            "observed_outcome": d["outcome"],
            "syndrome_class": d["syndrome_class"],
            "data_bit": d["data_bit"],
            "observed_mask_bit": d["observed_mask_bit"],
            "parity_bit": d["parity_bit"],
            "overall_bit": d["overall_bit"],
            "dbe_pair": d["dbe_pair_id"],
            "data_pattern": d["data_pattern"],
        })
        _sample_group(self.groups["mask_map"], {
            "observed_mask_kind": d["mask_kind"],
            "mask_context": d["mask_context"],
            "mask_alignment": d["mask_alignment"],
            "mask_clear_context": d["mask_clear_context"],
        })
        return d

    def report(self) -> dict[str, Any]:
        reports = {name: group.report() for name, group in self.groups.items()}
        reports["coverage_selfcheck"] = self.selfcheck_group.report()
        return reports


def _extract_ids(text: str, prefix: str) -> set[str]:
    return set(re.findall(rf"\b({prefix}-[A-Z0-9-]+)\b", text))


def _read_spec_ids() -> tuple[set[str], set[str], set[str], set[str], set[str]]:
    project = Path(__file__).resolve().parent
    design_text = (project / "docs/spec/design" / f"{DUT}.md").read_text(encoding="utf-8")
    verification_text = (
        project / "docs/spec/verification" / f"{DUT}.md"
    ).read_text(encoding="utf-8")
    behavior_groups = _extract_ids(design_text, "G")
    requirements = _extract_ids(design_text, "REQ")
    checkpoints = _extract_ids(design_text, "C")
    scenario_ids = _extract_ids(verification_text, "S")
    # Remove words that match the prefix pattern but are not scenario IDs.
    scenario_ids = {s for s in scenario_ids if s in FORMAL_GROUP_TRACEABILITY_SCENARIOS | set(OUT_OF_DOMAIN_SCENARIOS)}
    return behavior_groups, requirements, checkpoints, scenario_ids, set()


FORMAL_GROUP_TRACEABILITY_SCENARIOS = {
    scenario
    for item in FORMAL_GROUP_TRACEABILITY.values()
    for scenario in item["scenarios"]
}


def _collect_group_text() -> str:
    parts = []
    for key, definition in FORMAL_GROUPS.items():
        parts.append(_trace_description(key))
    parts.extend(OUT_OF_DOMAIN_SCENARIOS.keys())
    return "\n".join(parts)


def _check_traceability() -> list[str]:
    errors: list[str] = []
    behavior_groups, requirements, checkpoints, scenario_ids, _ = _read_spec_ids()
    expected_requirements = {
        req for item in FORMAL_GROUP_TRACEABILITY.values() for req in item["requirements"]
    }
    expected_checkpoints = {
        cp for item in FORMAL_GROUP_TRACEABILITY.values() for cp in item["checkpoints"]
    }
    expected_scenarios = FORMAL_GROUP_TRACEABILITY_SCENARIOS
    expected_groups = {
        item["behavior_group"] for item in FORMAL_GROUP_TRACEABILITY.values()
    }
    for label, expected, observed in (
        ("behavior_groups", expected_groups, behavior_groups),
        ("requirements", expected_requirements, requirements),
        ("checkpoints", expected_checkpoints, checkpoints),
        ("scenarios", expected_scenarios, scenario_ids),
    ):
        missing = sorted(expected - observed)
        extra = sorted(observed - expected - set(OUT_OF_DOMAIN_SCENARIOS))
        if missing:
            errors.append(f"{label}: missing from spec mapping: {missing}")
        if extra and label != "scenarios":
            errors.append(f"{label}: spec IDs not mapped to a formal group: {extra}")
        if label == "scenarios":
            extra_active = sorted(
                observed - expected - set(OUT_OF_DOMAIN_SCENARIOS)
            )
            if extra_active:
                errors.append(f"active scenarios not mapped: {extra_active}")
    text = _collect_group_text()
    for identifier in sorted(
        expected_groups | expected_requirements | expected_checkpoints | expected_scenarios
    ):
        if identifier not in text:
            errors.append(f"identifier {identifier} missing from coverage descriptions")
    for identifier in OUT_OF_DOMAIN_SCENARIOS:
        if identifier not in text:
            errors.append(f"out-of-domain scenario {identifier} not documented")
    for checkpoint in sorted(expected_checkpoints):
        mapping = CHECKPOINT_COVERAGE.get(checkpoint)
        if mapping is None:
            errors.append(f"checkpoint {checkpoint} has no coverage implementation mapping")
            continue
        if mapping["group"] not in FORMAL_GROUPS:
            errors.append(f"checkpoint {checkpoint} maps to unknown group {mapping['group']}")
        if not mapping["coverpoints"]:
            errors.append(f"checkpoint {checkpoint} has no coverpoint mapping")
        if not mapping["sampling"]:
            errors.append(f"checkpoint {checkpoint} has no sampling entry")
    return errors


def _check_column_map() -> list[str]:
    errors: list[str] = []
    if len(DATA_COLUMNS) != DATA_BITS or len(set(DATA_COLUMNS)) != DATA_BITS:
        errors.append("data column map is not 36 distinct columns")
    if set(DATA_COLUMNS) & set(PARITY_COLUMNS):
        errors.append("data and parity columns overlap")
    for column in DATA_COLUMNS:
        if column < 1 or column > 42 or (column & (column - 1)) == 0:
            errors.append(f"invalid data column {column}")
    for i, column in enumerate(DATA_COLUMNS):
        if _syndrome(1 << i) != column:
            errors.append(f"data bit {i} syndrome mismatch: {_syndrome(1 << i)} != {column}")
    for j, column in enumerate(PARITY_COLUMNS):
        if _syndrome(1 << (DATA_BITS + j)) != column:
            errors.append(
                f"parity bit {j} syndrome mismatch: {_syndrome(1 << (DATA_BITS + j))} != {column}"
            )
    if _syndrome(1 << OVERALL_BIT) != 0:
        errors.append("overall parity bit must not affect syndrome")
    for s in range(64):
        if _syndrome_class(s) not in (0, 1, 2, 3):
            errors.append(f"syndrome {s} has no category")
    return errors


def _check_classifier() -> list[str]:
    errors: list[str] = []
    cases = [
        ("no_error", 0, 0, CLASS_NO_ERROR),
        ("sbe_data", 1 << 0, 1 << 0, CLASS_SBE_DATA),
        ("sbe_parity", 1 << DATA_BITS, 1 << DATA_BITS, CLASS_SBE_PARITY),
        ("sbe_overall", 1 << OVERALL_BIT, 1 << OVERALL_BIT, CLASS_SBE_OVERALL),
        ("dbe", (1 << 0) | (1 << 1), (1 << 0) | (1 << 1), CLASS_DBE),
        # columns 3^5^6^0 = 0, weight 4 -> P=0,S=0 undetected
        ("multi_undetected", (1 << 0) | (1 << 1) | (1 << 2) | (1 << OVERALL_BIT),
         (1 << 0) | (1 << 1) | (1 << 2) | (1 << OVERALL_BIT), CLASS_MULTI_UNDETECTED),
        # columns 3^5^6 = 0, weight 3 -> P=1,S=0 miscorrect
        ("multi_miscorrect", (1 << 0) | (1 << 1) | (1 << 2),
         (1 << 0) | (1 << 1) | (1 << 2), CLASS_MULTI_MISCORRECT),
    ]
    for name, encoded, error_vector, expected in cases:
        actual = _classify(error_vector, encoded)
        if actual != expected:
            errors.append(f"classifier {name}: got {actual}, expected {expected}")
    outcome_cases = [
        (0, 0, 0, 0, OUTCOME_GATED_ZERO),
        (1, 0, 0, 0, OUTCOME_NO_FLAGS),
        (1, 1, 0, 1 << 3, OUTCOME_CORR_DATA_MASK),
        (1, 1, 0, 0, OUTCOME_CORR_ZERO_MASK),
        (1, 0, 1, 0, OUTCOME_UNCORRECTABLE),
    ]
    for valid, corr, uncorr, mask, expected in outcome_cases:
        actual = _observed_outcome(valid, corr, uncorr, mask)
        if actual != expected:
            errors.append(f"outcome: got {actual}, expected {expected}")
    return errors


def _check_mask_buckets() -> list[str]:
    errors: list[str] = []
    if _mask_kind(0) != 0:
        errors.append("zero mask bucket mismatch")
    for i in range(DATA_BITS):
        if _mask_kind(1 << i) != i + 1:
            errors.append(f"one-hot mask bit {i} bucket mismatch")
    if _mask_kind(3) != 37:
        errors.append("multi-hot mask must be illegal bucket 37")
    for i, column in enumerate(DATA_COLUMNS):
        if _mask_alignment(1, 1, column, 1 << i) != i:
            errors.append(f"mask alignment data column {i} mismatch")
    if _mask_alignment(1, 1, DATA_COLUMNS[0], 0) != 36:
        errors.append("mask alignment mismatch must not map to a data bin")
    if _mask_alignment(1, 1, PARITY_COLUMNS[0], 0) != 37:
        errors.append("mask alignment non-data context must map to na")
    clear_cases = [
        (0, 0, 0, 0, 0, 0),
        (1, 0, 0, 0, 0, 1),
        (1, 0, 1, 5, 0, 2),
        (1, 1, 0, PARITY_COLUMNS[0], 0, 3),
        (1, 1, 0, 0, 0, 4),
        (1, 1, 0, 43, 0, 5),
    ]
    for valid, corr, uncorr, syndrome, mask, expected in clear_cases:
        actual = _mask_clear_context(valid, corr, uncorr, syndrome, mask)
        if actual != expected:
            errors.append(f"mask clear context: got {actual}, expected {expected}")
    return errors


# Explicit checkpoint -> coverage group/coverpoints/sampling traceability.
CHECKPOINT_COVERAGE = {
    "C-VALID-GATE": {
        "group": "valid_gate",
        "coverpoints": ["valid", "input_class", "valid_x_input_class", "gated_zero"],
        "sampling": "CoverageSampler.sample -> valid_gate (same-cycle ports after CombStable)",
    },
    "C-COMB-STATELESS": {
        "group": "comb_stateless",
        "coverpoints": ["repeat_consistent", "sequence_transition", "sequence_switched", "port_audit"],
        "sampling": "CoverageSampler.sample -> comb_stateless (repeat and sequence snapshots)",
    },
    "C-NOERR": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "data_pattern"],
        "sampling": "CoverageSampler.sample -> secded_class (no-error codeword snapshot)",
    },
    "C-SBE-DATA": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "data_bit", "observed_mask_bit"],
        "sampling": "CoverageSampler.sample -> secded_class (data single-bit snapshot)",
    },
    "C-SBE-PARITY": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "parity_bit"],
        "sampling": "CoverageSampler.sample -> secded_class (parity single-bit snapshot)",
    },
    "C-SBE-OVERALL": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "overall_bit"],
        "sampling": "CoverageSampler.sample -> secded_class (overall single-bit snapshot)",
    },
    "C-DBE": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "dbe_pair"],
        "sampling": "CoverageSampler.sample -> secded_class (two-bit pair snapshot)",
    },
    "C-UNDETECTED": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "syndrome_class"],
        "sampling": "CoverageSampler.sample -> secded_class (controlled P=0,S=0 multi-bit snapshot)",
    },
    "C-MISCORRECT": {
        "group": "secded_class",
        "coverpoints": ["scenario_class", "observed_outcome", "syndrome_class"],
        "sampling": "CoverageSampler.sample -> secded_class (controlled P=1 multi-bit snapshot)",
    },
    "C-MASK-MAP": {
        "group": "mask_map",
        "coverpoints": ["observed_mask_kind", "mask_context", "mask_alignment", "mask_clear_context"],
        "sampling": "CoverageSampler.sample -> mask_map (36-bit mask snapshot)",
    },
}


class DutObservationMonitor:
    """Capture actual exported DUT ports into an immutable coverage snapshot.

    This is the real observation path for the combinational DUT: after inputs
    settle and the three outputs are read, the same snapshot is compared against
    the independent model and sampled into the formal coverage groups.
    """

    def __init__(self, sampler: CoverageSampler | None = None):
        self.sampler = sampler if sampler is not None else CoverageSampler()
        self.last_snapshot: CoverageSnapshot | None = None

    @staticmethod
    def capture(
        dut: Any,
        *,
        error_vector: int | None = None,
        repeat_match: bool | None = None,
        prev_class: int | None = None,
        port_audit_ok: bool | None = None,
    ) -> CoverageSnapshot:
        return CoverageSnapshot(
            valid=int(dut.io_valid.value),
            encoded=int(dut.io_encoded.value),
            error_mask=int(dut.io_errorMask.value),
            correctable=int(dut.io_correctable.value),
            uncorrectable=int(dut.io_uncorrectable.value),
            error_vector=error_vector,
            repeat_match=repeat_match,
            prev_class=prev_class,
            port_audit_ok=port_audit_ok,
        )

    def sample(self, snapshot: CoverageSnapshot) -> dict[str, Any]:
        self.last_snapshot = snapshot
        return self.sampler.sample(snapshot)

    def sample_dut(self, dut: Any, **kwargs: Any) -> dict[str, Any]:
        return self.sample(self.capture(dut, **kwargs))


def sample_dut_observation(
    dut: Any,
    sampler: CoverageSampler | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Convenience entry point for env/checker to capture and sample one DUT observation."""
    monitor = DutObservationMonitor(sampler)
    return monitor.sample_dut(dut, **kwargs)


def run_self_checks() -> dict[str, Any]:
    """Run auxiliary coverage self-checks (capture=False group only)."""
    errors: list[str] = []
    errors.extend(_check_traceability())
    errors.extend(_check_column_map())
    errors.extend(_check_classifier())
    errors.extend(_check_mask_buckets())
    if errors:
        raise AssertionError("coverage self-check failed: " + "; ".join(errors))
    selfcheck = COVERAGE_SELFCHECK_GROUP.instantiate(
        f"{DUT}.coverage_selfcheck", capture=False
    )
    _sample_group(selfcheck, {
        "traceability_ids": 1,
        "candidate_column_map": 1,
        "classifier_branches": 1,
        "mask_buckets": 1,
    })
    report = selfcheck.report() if hasattr(selfcheck, "report") else None
    if not report:
        raise AssertionError("coverage self-check report is empty")
    return {"ok": True, "errors": [], "report": report}
