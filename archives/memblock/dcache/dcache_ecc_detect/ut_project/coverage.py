"""Functional coverage model for DCacheEccDetect.

The model maps every active behavior family, requirement, checkpoint and
scenario in ``docs/spec/design/DCacheEccDetect.md`` and
``docs/spec/verification/DCacheEccDetect.md`` to Toffee coverage groups.

Traceability (group -> requirements / checkpoints / scenarios / observed fields):

* ``valid_gate``:
  R-VALID-GATE -> C-VALID-GATE -> S-VALID-GATE-ZERO.
  Samples the actual ``io_valid`` input and the observed gating outcome
  derived from the three exported output pins.
* ``decode_class``:
  R-NO-ERROR -> C-NO-ERROR -> S-NO-ERROR-BOUNDARY;
  R-DED -> C-DED -> S-DED-ALL-PAIRS;
  R-CLASS-MUTEX -> C-CLASS-MUTEX -> S-CLASS-MUTEX.
  Samples the observed classification from actual outputs and the mutual
  exclusion pair of ``io_correctable`` / ``io_uncorrectable``.
* ``error_mask``:
  R-SEC-DATA-MASK -> C-SEC-DATA-MASK -> S-SEC-DATA-BIT;
  R-SEC-PARITY-MASK -> C-SEC-PARITY-MASK -> S-SEC-PARITY-BIT.
  Samples the actual 16-bit ``io_errorMask`` output value (zero or each
  one-hot position) and the legal single-error encoded bit position from
  the transaction metadata.
* ``comb_structure``:
  R-COMB-NOCLK -> C-COMB-NOCLK -> S-COMB-HISTORY.
  Samples the A->B->A->C->A history phase of the real input snapshot.
* ``multi_bit_open_observation`` (auxiliary, ``capture=False``):
  R-MULTI-OPEN -> C-MULTI-OPEN -> S-MULTI-BIT-OPEN (deferred/open).
  Observation only; there is no independent expected value for >=3 flip
  errors, so this group is isolated from the formal functional coverage
  target and must not be used as a correctness oracle.

The DUT is purely combinational: no clock, reset, handshake or history
state.  The environment captures one immutable snapshot after the inputs
have propagated (``CombStable()``), runs the independent model/checker on
that same snapshot, and then samples the real observed fields through
``snapshot_fields()`` / ``sample_snapshot()``.  Functional bins only count
observed values; they never substitute for the independent comparison.
"""

from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef


# ---------------------------------------------------------------------------
# Stimulus/snapshot field encodings shared with transactions and monitor.
# ---------------------------------------------------------------------------

DATA_BITS = 16
ENCODED_BITS = 22
NO_SINGLE_ERROR = 22
NOT_HISTORY_SAMPLE = 5

# ``stimulus_error_domain`` values (legal input domain of SECDED codewords).
STIM_NO_ERROR = 0
STIM_DATA_SINGLE = 1
STIM_PARITY_SINGLE = 2
STIM_DOUBLE = 3
STIM_IRREGULAR = 4

# ``history_phase`` values for the A -> B -> A -> C -> A sequence.
HISTORY_A_FIRST = 0
HISTORY_B_SINGLE = 1
HISTORY_A_MID = 2
HISTORY_C_DOUBLE = 3
HISTORY_A_LAST = 4

# ``observed_class`` values derived from actual io_valid and outputs.
OBS_GATED_ZERO = 0
OBS_NO_ERROR = 1
OBS_CORRECTABLE = 2
OBS_UNCORRECTABLE = 3

# ``class_mutex_pair`` values derived from actual classification outputs.
PAIR_BOTH_ZERO = 0
PAIR_CORRECTABLE_ONLY = 1
PAIR_UNCORRECTABLE_ONLY = 2

# ``gate_outcome`` values derived from actual io_valid and outputs.
GATE_VALID_LOW_CLEAR = 0
GATE_VALID_HIGH_CLEAR = 1
GATE_VALID_HIGH_ERROR = 2

# ``flip_count_parity`` values for the auxiliary open-domain observation.
MULTI_PARITY_EVEN = 0
MULTI_PARITY_ODD = 1
MULTI_NOT_APPLICABLE = 2


# ---------------------------------------------------------------------------
# Formal functional coverage groups (captured in the functional JSON report).
# ---------------------------------------------------------------------------

VALID_GATE = CoverGroupDef(
    "valid_gate",
    (
        CoverPointDef(
            "io_valid",
            {
                "valid_low": Bin.values(0),
                "valid_high": Bin.values(1),
            },
            description=(
                "C-VALID-GATE R-VALID-GATE S-VALID-GATE-ZERO: "
                "actual io_valid level gate (0 clears all three outputs, 1 decodes)"
            ),
        ),
        CoverPointDef(
            "gate_outcome",
            {
                "valid_low_outputs_clear": Bin.values(GATE_VALID_LOW_CLEAR),
                "valid_high_outputs_clear": Bin.values(GATE_VALID_HIGH_CLEAR),
                "valid_high_error_reported": Bin.values(GATE_VALID_HIGH_ERROR),
            },
            description=(
                "C-VALID-GATE R-VALID-GATE S-VALID-GATE-ZERO: "
                "gating outcome observed on io_correctable/io_uncorrectable/io_errorMask"
            ),
        ),
    ),
)

DECODE_CLASS = CoverGroupDef(
    "decode_class",
    (
        CoverPointDef(
            "observed_class",
            {
                "gated_zero": Bin.values(OBS_GATED_ZERO),
                "no_error": Bin.values(OBS_NO_ERROR),
                "correctable": Bin.values(OBS_CORRECTABLE),
                "uncorrectable": Bin.values(OBS_UNCORRECTABLE),
            },
            description=(
                "C-NO-ERROR R-NO-ERROR S-NO-ERROR-BOUNDARY; "
                "C-DED R-DED S-DED-ALL-PAIRS: observed decoded class from actual outputs"
            ),
        ),
        CoverPointDef(
            "class_mutex_pair",
            {
                "both_zero": Bin.values(PAIR_BOTH_ZERO),
                "correctable_only": Bin.values(PAIR_CORRECTABLE_ONLY),
                "uncorrectable_only": Bin.values(PAIR_UNCORRECTABLE_ONLY),
            },
            description=(
                "C-CLASS-MUTEX R-CLASS-MUTEX S-CLASS-MUTEX: "
                "actual io_correctable/io_uncorrectable pair; both-high is not a legal bin"
            ),
        ),
        CoverPointDef(
            "stimulus_error_domain",
            {
                "no_error": Bin.values(STIM_NO_ERROR),
                "data_single": Bin.values(STIM_DATA_SINGLE),
                "parity_single": Bin.values(STIM_PARITY_SINGLE),
                "double": Bin.values(STIM_DOUBLE),
                "irregular_or_arbitrary": Bin.values(STIM_IRREGULAR),
            },
            description=(
                "C-NO-ERROR C-SEC-DATA-MASK C-SEC-PARITY-MASK C-DED C-CLASS-MUTEX: "
                "legal stimulus error-domain class of the sampled transaction"
            ),
        ),
    ),
)

ERROR_MASK = CoverGroupDef(
    "error_mask",
    (
        CoverPointDef(
            "observed_data_mask",
            {
                "mask_zero": Bin.values(0),
                **{
                    f"mask_bit_{i:02d}": Bin.values(1 << i)
                    for i in range(DATA_BITS)
                },
            },
            description=(
                "C-SEC-DATA-MASK R-SEC-DATA-MASK S-SEC-DATA-BIT; "
                "C-SEC-PARITY-MASK C-DED C-NO-ERROR: actual 16-bit io_errorMask value"
            ),
        ),
        CoverPointDef(
            "single_error_bit",
            {
                **{
                    f"bit_{i:02d}": Bin.values(i)
                    for i in range(ENCODED_BITS)
                },
                "no_single_error": Bin.values(NO_SINGLE_ERROR),
            },
            description=(
                "C-SEC-DATA-MASK R-SEC-DATA-MASK S-SEC-DATA-BIT; "
                "C-SEC-PARITY-MASK R-SEC-PARITY-MASK S-SEC-PARITY-BIT: "
                "encoded bit flipped by a legal single-bit error transaction "
                "(0..15 data, 16..21 parity/overall, 22 no single error)"
            ),
        ),
    ),
)

COMB_STRUCTURE = CoverGroupDef(
    "comb_structure",
    (
        CoverPointDef(
            "history_phase",
            {
                "A_first": Bin.values(HISTORY_A_FIRST),
                "B_single": Bin.values(HISTORY_B_SINGLE),
                "A_mid": Bin.values(HISTORY_A_MID),
                "C_double_or_irregular": Bin.values(HISTORY_C_DOUBLE),
                "A_last": Bin.values(HISTORY_A_LAST),
                "not_history_sample": Bin.values(NOT_HISTORY_SAMPLE),
            },
            description=(
                "C-COMB-NOCLK R-COMB-NOCLK S-COMB-HISTORY: "
                "position of the real input snapshot in the A->B->A->C->A history sequence"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary observation group (isolated from formal functional coverage).
# ---------------------------------------------------------------------------

MULTI_BIT_OPEN_OBSERVATION = CoverGroupDef(
    "multi_bit_open_observation",
    (
        CoverPointDef(
            "observed_multibit_class",
            {
                "gated_zero": Bin.values(OBS_GATED_ZERO),
                "no_error_like": Bin.values(OBS_NO_ERROR),
                "correctable_observed": Bin.values(OBS_CORRECTABLE),
                "uncorrectable_observed": Bin.values(OBS_UNCORRECTABLE),
            },
            description=(
                "C-MULTI-OPEN R-MULTI-OPEN S-MULTI-BIT-OPEN: "
                "open/deferred >=3-bit characterization only; no correctness oracle"
            ),
        ),
        CoverPointDef(
            "flip_count_parity",
            {
                "even_flips": Bin.values(MULTI_PARITY_EVEN),
                "odd_flips": Bin.values(MULTI_PARITY_ODD),
                "not_multi_bit": Bin.values(MULTI_NOT_APPLICABLE),
            },
            description=(
                "R-MULTI-OPEN S-MULTI-BIT-OPEN: recorded flip-count parity for "
                "open-domain observation; not a formal goal or expected value"
            ),
        ),
    ),
)


FORMAL_GROUPS: Dict[str, CoverGroupDef] = {
    "valid_gate": VALID_GATE,
    "decode_class": DECODE_CLASS,
    "error_mask": ERROR_MASK,
    "comb_structure": COMB_STRUCTURE,
}

AUXILIARY_GROUPS: Dict[str, CoverGroupDef] = {
    "multi_bit_open_observation": MULTI_BIT_OPEN_OBSERVATION,
}

ALL_GROUPS: Dict[str, CoverGroupDef] = {**FORMAL_GROUPS, **AUXILIARY_GROUPS}

# The exact checkpoint IDs expected in descriptions; used by the consistency
# self-check in tests so a renamed or dropped checkpoint is detected.
CHECKPOINT_IDS: Tuple[str, ...] = (
    "C-VALID-GATE",
    "C-NO-ERROR",
    "C-SEC-DATA-MASK",
    "C-SEC-PARITY-MASK",
    "C-DED",
    "C-CLASS-MUTEX",
    "C-COMB-NOCLK",
    "C-MULTI-OPEN",
)

REQUIREMENT_IDS: Tuple[str, ...] = (
    "R-VALID-GATE",
    "R-NO-ERROR",
    "R-SEC-DATA-MASK",
    "R-SEC-PARITY-MASK",
    "R-DED",
    "R-CLASS-MUTEX",
    "R-COMB-NOCLK",
    "R-MULTI-OPEN",
)

SCENARIO_IDS: Tuple[str, ...] = (
    "S-VALID-GATE-ZERO",
    "S-NO-ERROR-BOUNDARY",
    "S-SEC-DATA-BIT",
    "S-SEC-PARITY-BIT",
    "S-DED-ALL-PAIRS",
    "S-CLASS-MUTEX",
    "S-COMB-HISTORY",
    "S-MULTI-BIT-OPEN",
)


# ---------------------------------------------------------------------------
# Real snapshot -> observed field derivation (no DUT model, no expected
# computation: only classification of what was actually observed).
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CoverageSnapshot:
    """Immutable snapshot of the real DUT transaction for coverage sampling.

    ``io_*`` fields are the actual port values sampled after the inputs
    settled.  Stimulus fields describe the legal transaction that was
    offered (which encoded bit was flipped, which history step, whether the
    operation was in the open >=3-bit domain); they come from the
    transaction/metadata path, not from the DUT or expected model.
    """

    io_valid: int
    io_encoded: int
    io_correctable: int
    io_uncorrectable: int
    io_error_mask: int
    stimulus_error_domain: int = STIM_NO_ERROR
    single_error_bit: int = NO_SINGLE_ERROR
    history_phase: int = NOT_HISTORY_SAMPLE
    flip_count_parity: int = MULTI_NOT_APPLICABLE


def gate_outcome_code(snapshot: CoverageSnapshot) -> int:
    """Classify the actual valid-gate outcome; -1 means no legal bin."""
    outputs_zero = (
        snapshot.io_correctable == 0
        and snapshot.io_uncorrectable == 0
        and snapshot.io_error_mask == 0
    )
    if snapshot.io_valid == 0:
        return GATE_VALID_LOW_CLEAR if outputs_zero else -1
    if snapshot.io_valid != 1:
        return -1
    if outputs_zero:
        return GATE_VALID_HIGH_CLEAR
    if (
        snapshot.io_correctable in (0, 1)
        and snapshot.io_uncorrectable in (0, 1)
        and (snapshot.io_correctable == 1 or snapshot.io_uncorrectable == 1)
        and snapshot.io_error_mask >= 0
    ):
        return GATE_VALID_HIGH_ERROR
    return -1


def observed_class_code(snapshot: CoverageSnapshot) -> int:
    """Classify actual outputs into the observed decode class; -1 = illegal."""
    outputs_zero = (
        snapshot.io_correctable == 0
        and snapshot.io_uncorrectable == 0
        and snapshot.io_error_mask == 0
    )
    if snapshot.io_valid == 0:
        return OBS_GATED_ZERO if outputs_zero else -1
    if snapshot.io_valid != 1:
        return -1
    if outputs_zero:
        return OBS_NO_ERROR
    if snapshot.io_correctable == 1 and snapshot.io_uncorrectable == 0:
        return OBS_CORRECTABLE
    if snapshot.io_correctable == 0 and snapshot.io_uncorrectable == 1:
        return OBS_UNCORRECTABLE
    return -1


def class_mutex_pair_code(snapshot: CoverageSnapshot) -> int:
    """Classify actual classification outputs; -1 for the illegal both-high."""
    correctable = snapshot.io_correctable
    uncorrectable = snapshot.io_uncorrectable
    if correctable not in (0, 1) or uncorrectable not in (0, 1):
        return -1
    if correctable == 0 and uncorrectable == 0:
        return PAIR_BOTH_ZERO
    if correctable == 1 and uncorrectable == 0:
        return PAIR_CORRECTABLE_ONLY
    if correctable == 0 and uncorrectable == 1:
        return PAIR_UNCORRECTABLE_ONLY
    return -1


def snapshot_fields(snapshot: CoverageSnapshot) -> Dict[str, Dict[str, int]]:
    """Map one real snapshot to the field dictionaries of every group.

    The environment/monitor calls this after it captured the actual output
    pins (and built the transaction metadata) and then samples the runtime
    group objects.  Values outside the legal bins are passed through as -1
    or their raw value so the functional bin is simply not hit; the
    independent checker/assertions remain responsible for failing the test.
    """
    observed_class = observed_class_code(snapshot)
    pair_class = class_mutex_pair_code(snapshot)
    return {
        "valid_gate": {
            "io_valid": snapshot.io_valid,
            "gate_outcome": gate_outcome_code(snapshot),
        },
        "decode_class": {
            "observed_class": observed_class,
            "class_mutex_pair": pair_class,
            "stimulus_error_domain": snapshot.stimulus_error_domain,
        },
        "error_mask": {
            "observed_data_mask": snapshot.io_error_mask,
            "single_error_bit": snapshot.single_error_bit,
        },
        "comb_structure": {
            "history_phase": snapshot.history_phase,
        },
        "multi_bit_open_observation": {
            "observed_multibit_class": observed_class,
            "flip_count_parity": snapshot.flip_count_parity,
        },
    }


def instantiate_groups(prefix: str = "dcache_ecc_detect"):
    """Instantiate every group definition under a stable runtime name.

    Formal groups are auto-captured into the signed functional coverage
    report.  The auxiliary open-domain observation group is instantiated with
    ``capture=False`` so it can still be sampled locally for self-checks but
    is isolated from the formal functional coverage goal, matching its
    deferred/open status in the verification spec.
    """
    return {
        name: definition.instantiate(
            f"{prefix}.{name}", capture=name in FORMAL_GROUPS
        )
        for name, definition in ALL_GROUPS.items()
    }


def sample_snapshot(groups, snapshot: CoverageSnapshot) -> None:
    """Sample every runtime group from one already-captured real snapshot.

    ``groups`` is the mapping returned by ``instantiate_groups()``.  The
    caller must use the same snapshot for the independent comparison and
    this sampling path (single consumer path for check and coverage).
    """
    fields = snapshot_fields(snapshot)
    for name, values in fields.items():
        group = groups.get(name)
        if group is not None:
            group.sample(values)


def checkpoint_description_ids() -> Tuple[str, ...]:
    """Return checkpoint IDs present in coverpoint descriptions."""
    found = []
    for group in ALL_GROUPS.values():
        points = getattr(group, "points", None) or getattr(group, "coverpoints", ())
        for point in points:
            text = getattr(point, "description", "") or ""
            for cid in CHECKPOINT_IDS:
                if cid in text and cid not in found:
                    found.append(cid)
    return tuple(found)


# Structured traceability used by the checkpoint batch checks and later
# consistency tests.  Legal stimulus, sampling phase, validity condition and
# the independent comparison location are kept next to the coverpoint IDs.
GROUP_TRACEABILITY: Dict[str, Dict[str, object]] = {
    "valid_gate": {
        "requirements": ("R-VALID-GATE",),
        "checkpoints": ("C-VALID-GATE",),
        "scenarios": ("S-VALID-GATE-ZERO",),
        "legal_stimulus": (
            "io_encoded arbitrary 22-bit value (0, all ones, legal codewords, "
            "single-error, double-error, irregular); io_valid=0 for gating"
        ),
        "sampling_phase": (
            "one stable combinational snapshot after input change; no clock, "
            "reset or handshake edge"
        ),
        "valid_condition": (
            "actual exported io_valid/io_correctable/io_uncorrectable/"
            "io_errorMask values captured by monitor"
        ),
        "comparison_location": (
            "model/checker valid-gate comparison on the same captured snapshot "
            "(expected 0/0/16'h0000 when io_valid=0)"
        ),
        "fields": ("io_valid", "gate_outcome"),
    },
    "decode_class": {
        "requirements": ("R-NO-ERROR", "R-DED", "R-CLASS-MUTEX"),
        "checkpoints": ("C-NO-ERROR", "C-DED", "C-CLASS-MUTEX"),
        "scenarios": (
            "S-NO-ERROR-BOUNDARY",
            "S-DED-ALL-PAIRS",
            "S-CLASS-MUTEX",
        ),
        "legal_stimulus": (
            "io_valid in {0,1}; valid SECDED codewords with 0/1/2 bit errors "
            "from legal data values plus representative irregular words for "
            "the mutex invariant only"
        ),
        "sampling_phase": (
            "one stable combinational snapshot after input change; no clock, "
            "reset or handshake edge"
        ),
        "valid_condition": (
            "actual exported io_correctable/io_uncorrectable pair and "
            "independent stimulus error-domain metadata"
        ),
        "comparison_location": (
            "model/checker classification comparison and mutex invariant on "
            "the same captured snapshot; both-high has no legal bin"
        ),
        "fields": ("observed_class", "class_mutex_pair", "stimulus_error_domain"),
    },
    "error_mask": {
        "requirements": ("R-SEC-DATA-MASK", "R-SEC-PARITY-MASK"),
        "checkpoints": ("C-SEC-DATA-MASK", "C-SEC-PARITY-MASK"),
        "scenarios": ("S-SEC-DATA-BIT", "S-SEC-PARITY-BIT"),
        "legal_stimulus": (
            "valid SECDED codewords with one flipped data bit (0..15, all "
            "positions) or one flipped parity/overall bit (16..21, all "
            "positions); no flip and 2-bit flips hit the no_single_error bin"
        ),
        "sampling_phase": (
            "one stable combinational snapshot after input change; no clock, "
            "reset or handshake edge"
        ),
        "valid_condition": (
            "actual exported 16-bit io_errorMask and legal transaction "
            "metadata identifying the single flipped encoded bit"
        ),
        "comparison_location": (
            "model/checker expected one-hot data mask or zero parity mask on "
            "the same captured snapshot"
        ),
        "fields": ("observed_data_mask", "single_error_bit"),
    },
    "comb_structure": {
        "requirements": ("R-COMB-NOCLK",),
        "checkpoints": ("C-COMB-NOCLK",),
        "scenarios": ("S-COMB-HISTORY",),
        "legal_stimulus": (
            "A->B->A->C->A input history with stable hold at each point "
            "(A legal no-error, B single error, C double error or irregular); "
            "no clock, reset, handshake or backpressure sequence"
        ),
        "sampling_phase": (
            "one stable combinational snapshot per history point after input "
            "change; repeated A points sampled at different history positions"
        ),
        "valid_condition": (
            "actual exported three outputs at each history-phase snapshot; "
            "A repeat equality is compared across positions"
        ),
        "comparison_location": (
            "model/checker history/consistency comparison on the same captured "
            "snapshots (same input -> same output)"
        ),
        "fields": ("history_phase",),
    },
    "multi_bit_open_observation": {
        "requirements": ("R-MULTI-OPEN",),
        "checkpoints": ("C-MULTI-OPEN",),
        "scenarios": ("S-MULTI-BIT-OPEN",),
        "legal_stimulus": (
            "valid SECDED codewords with >=3 flipped bits (odd/even, with or "
            "without overall parity bit); characterization only, deferred"
        ),
        "sampling_phase": (
            "one stable combinational snapshot after input change; no clock, "
            "reset or handshake edge"
        ),
        "valid_condition": (
            "actual exported outputs and transaction flip metadata; group is "
            "capture=False and does not define a correctness target"
        ),
        "comparison_location": (
            "none for correctness: R-MULTI-OPEN is open/deferred; observation "
            "is isolated from formal expected comparison and functional goal"
        ),
        "fields": ("observed_multibit_class", "flip_count_parity"),
    },
}


__all__ = [
    "ALL_GROUPS",
    "AUXILIARY_GROUPS",
    "CHECKPOINT_IDS",
    "COMB_STRUCTURE",
    "CoverageSnapshot",
    "DECODE_CLASS",
    "ERROR_MASK",
    "FORMAL_GROUPS",
    "GROUP_TRACEABILITY",
    "MULTI_BIT_OPEN_OBSERVATION",
    "REQUIREMENT_IDS",
    "SCENARIO_IDS",
    "VALID_GATE",
    "checkpoint_description_ids",
    "instantiate_groups",
    "sample_snapshot",
    "snapshot_fields",
]
