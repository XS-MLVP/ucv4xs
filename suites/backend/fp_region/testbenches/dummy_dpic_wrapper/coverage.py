"""Functional coverage model for ``DummyDPICWrapper_PhyFpRegState``.

The RTL has **no output ports**: it samples 256 x 64-bit values plus an 8-bit
core id on every rising ``clock`` edge with ``enable = ~reset`` and forwards
them to the DPI-C endpoint ``v_difftest_PhyFpRegState``.  In the *registered*
build the ``DIFFTEST`` macro is not defined (``Q-CONFIG`` open) and no approved
endpoint recorder is linked (``Q-ENV`` open), so the call body is compiled out
and the DPI call event / 257 arguments are **unobservable**.  Consequently this
module deliberately does **not** define bins for DPI call count, DPI argument
equality, compiled-in call-body presence, or endpoint linkage: sampling them
would fabricate a DPI result (``docs/spec/verification/DummyDPICWrapper_PhyFpRegState.md``
section "环境实现与采样链").  Those requirements are reported as *gaps*, not as
runtime coverage credit.

What remains observable and independently comparable at the single rising-edge
sampling point is the *edge stimulus space*: the acceptance class (``~reset``),
the reset/suppression history, the 256-value pattern class, and the 8-bit core-id
pattern class.  The monitor captures one immutable snapshot and the checker
compares it against the independently recorded offered stimulus, so a sample is
only credited when that comparison passes.  These bins are traceability for the
legal stimulus exercised, **not** proof of DPI forwarding or call count.

Traceability to the accepted verification specification
(``docs/spec/verification/DummyDPICWrapper_PhyFpRegState.md``):

* ``C-ACCEPT``         -> group ``accept``            (R-ACCEPT edge class)
* ``C-FORWARD-VALUE``  -> group ``value_classes``     (R-FORWARD-VALUE stimulus domain; forwarding equality gap)
* ``C-FORWARD-COREID`` -> group ``coreid_classes``    (R-FORWARD-COREID bit pattern; sign deferred)
* ``C-SUPPRESS-RESET`` -> group ``reset_sequence``    (R-SUPPRESS-RESET edge history; zero-call unobservable)
* ``C-RESET-RECOVER``  -> group ``reset_recover``     (R-RESET-RECOVER phase history)
* ``C-CALL-COUNT``     -> gap: DPI call event/count unobservable (Q-CONFIG/Q-ENV)
* ``C-ENV-LINK``       -> gap: no endpoint recorder (Q-ENV)
* ``C-COREID-SIGN``    -> deferred: Q-COREID unresolved (bit pattern only)
* ``C-COMPILE-GATE``   -> gap: static macro/netlist check, not runtime sampling
"""

from dataclasses import dataclass
from typing import Mapping, Sequence

from toffee import Bin, BinKind, CoverGroupDef, CoverPointDef


# ---------------------------------------------------------------------------
# Encodings shared by monitor and coverage bins.  They are deliberately small
# integers so the reporter is stable; descriptions carry the human meaning.
# ---------------------------------------------------------------------------
# edge class
EDGE_ACTIVE = 0      # enable = ~reset = 1
EDGE_SUPPRESSED = 1  # enable = ~reset = 0

# reset presence (reset_state point)
ABSENT = 0
PRESENT = 1

# value pattern class (stimulus shape)
PATTERN_ALL_ZERO = 0
PATTERN_ALL_ONE = 1
PATTERN_UNIQUE_INCREMENT = 2
PATTERN_SINGLE_BIT_WALK = 3
PATTERN_ADJACENT_DIFF = 4
PATTERN_MIXED = 5

# coreid bit-pattern class
COREID_ZERO = 0
COREID_ONE = 1
COREID_55 = 2
COREID_AA = 3
COREID_HIGH_BIT = 4   # 0x80
COREID_ALL_ONE = 5    # 0xff
COREID_OTHER = 6

# reset-recovery phase class
RECOVER_SUPPRESSED_WINDOW = 0
RECOVER_FIRST_AFTER_RELEASE = 1
RECOVER_LATER = 2


def classify_value_pattern(values: Sequence[int]) -> int:
    """Classify the 256 applied values into a distinguishable stimulus shape.

    This is a *stimulus* classifier used only for coverage; it is not an
    expected-value oracle.  The classes follow the sampling rationale in the
    verification specification (all-zero, all-one, unique increment, single-bit
    walk, adjacent-channel differ by one bit, otherwise mixed).
    """

    values = tuple(int(value) for value in values)
    if not values:
        return PATTERN_MIXED
    if all(value == 0 for value in values):
        return PATTERN_ALL_ZERO
    if all(value == (1 << 64) - 1 for value in values):
        return PATTERN_ALL_ONE
    if values == tuple(range(len(values))):
        return PATTERN_UNIQUE_INCREMENT
    if all(value != 0 and value.bit_count() == 1 for value in values):
        return PATTERN_SINGLE_BIT_WALK
    if all(
        (values[index] ^ values[index + 1]).bit_count() == 1
        for index in range(len(values) - 1)
    ):
        return PATTERN_ADJACENT_DIFF
    return PATTERN_MIXED


def classify_coreid(coreid: int) -> int:
    """Classify an 8-bit core-id bit pattern (identity only, no sign meaning)."""

    coreid = int(coreid) & 0xFF
    if coreid == 0x00:
        return COREID_ZERO
    if coreid == 0x01:
        return COREID_ONE
    if coreid == 0x55:
        return COREID_55
    if coreid == 0xAA:
        return COREID_AA
    if coreid == 0x80:
        return COREID_HIGH_BIT
    if coreid == 0xFF:
        return COREID_ALL_ONE
    return COREID_OTHER


# ---------------------------------------------------------------------------
# Coverage group definitions.  One group per observable behaviour family.
# Point descriptions keep the checkpoint ID so batch review and the checker can
# trace every bin to the accepted specification.
# ---------------------------------------------------------------------------
ACCEPT_DEF = CoverGroupDef(
    "accept",
    (
        CoverPointDef(
            "edge",
            {
                "accepted": Bin.values(EDGE_ACTIVE),
                "suppressed": Bin.values(EDGE_SUPPRESSED),
            },
            source="edge_class",
            description=(
                "C-ACCEPT / R-ACCEPT: accepted (reset=0) vs suppressed (reset=1) "
                "rising-edge classes; comparison is observed reset == offered reset"
            ),
        ),
    ),
    description="G-ACCEPT sampling acceptance (R-ACCEPT); observed at the rising edge",
)

VALUE_CLASSES_DEF = CoverGroupDef(
    "value_classes",
    (
        CoverPointDef(
            "pattern",
            {
                "all_zero": Bin.values(PATTERN_ALL_ZERO),
                "all_one": Bin.values(PATTERN_ALL_ONE),
                "unique_increment": Bin.values(PATTERN_UNIQUE_INCREMENT),
                "single_bit_walk": Bin.values(PATTERN_SINGLE_BIT_WALK),
                "adjacent_diff": Bin.values(PATTERN_ADJACENT_DIFF),
                "mixed": Bin.values(PATTERN_MIXED),
            },
            source="value_pattern",
            description=(
                "C-FORWARD-VALUE stimulus domain: exercised 256-value pattern "
                "classes at a legal edge; DPI argument equality stays a gap "
                "(Q-CONFIG/Q-ENV)"
            ),
        ),
    ),
    description=(
        "G-FORWARD value stimulus classes (R-FORWARD-VALUE); forwarding equality "
        "itself is unobservable in this build"
    ),
)

COREID_CLASSES_DEF = CoverGroupDef(
    "coreid_classes",
    (
        CoverPointDef(
            "pattern",
            {
                "zero_00": Bin.values(COREID_ZERO),
                "one_01": Bin.values(COREID_ONE),
                "alt_55": Bin.values(COREID_55),
                "alt_aa": Bin.values(COREID_AA),
                "high_80": Bin.values(COREID_HIGH_BIT),
                "all_ff": Bin.values(COREID_ALL_ONE),
                "other": Bin.values(COREID_OTHER),
            },
            source="coreid_class",
            description=(
                "C-FORWARD-COREID: exercised 8-bit coreid bit patterns; bit-pattern "
                "identity only, DPI argument equality and sign semantics are gaps"
            ),
        ),
    ),
    description=(
        "G-FORWARD coreid stimulus classes (R-FORWARD-COREID); sign deferred to "
        "C-COREID-SIGN"
    ),
)

RESET_SEQUENCE_DEF = CoverGroupDef(
    "reset_sequence",
    (
        CoverPointDef(
            "reset_state",
            {
                "asserted": Bin.values(PRESENT),
                "released": Bin.values(ABSENT),
            },
            source="reset_state",
            description=(
                "C-SUPPRESS-RESET / R-SUPPRESS-RESET: reset-asserted vs released "
                "edge history; the zero-call claim itself is a gap (no endpoint)"
            ),
        ),
    ),
    description="G-SUPPRESS reset-assertion history (R-SUPPRESS-RESET)",
)

RESET_RECOVER_DEF = CoverGroupDef(
    "reset_recover",
    (
        CoverPointDef(
            "phase",
            {
                "suppressed_window": Bin.values(RECOVER_SUPPRESSED_WINDOW),
                "first_edge_after_release": Bin.values(RECOVER_FIRST_AFTER_RELEASE),
                "later_edge": Bin.values(RECOVER_LATER),
            },
            source="recover_phase",
            description=(
                "C-RESET-RECOVER / R-RESET-RECOVER: suppressed window vs first "
                "post-release edge vs later edges; the call-count part is a gap"
            ),
        ),
    ),
    description="G-RESET reset/recovery edge history (R-RESET-RECOVER)",
)

#: Coverage policy actually encoded above.  The task does not override the
#: default goals, so every group and point targets 100% and every bin must be
#: hit at least once (``at_least=1``).  All bins are legally reachable from the
#: observable edge stimulus space; there are no ignore/illegal bins to hide an
#: outcome and no looser threshold to obtain green coverage.
COVERAGE_POLICY = {
    "group_goal": 100.0,
    "point_goal": 100.0,
    "point_weight": 1,
    "bin_at_least": 1,
    "ignore_bins": (),
    "illegal_bins": (),
    "crosses": (),
}

#: No cross is defined.  Every outcome in this DUT is a single-edge
#: classification (acceptance, reset history, value pattern, coreid pattern) and
#: the verification specification does not require a Cartesian product for this
#: stateless wrapper.
CROSS_RATIONALE = (
    "no cross: single-edge stimulus classes are independent per-edge "
    "classifications with no contract-required product"
)

#: Formal runtime groups in sampling order.
FORMAL_GROUP_DEFS = {
    "accept": ACCEPT_DEF,
    "value_classes": VALUE_CLASSES_DEF,
    "coreid_classes": COREID_CLASSES_DEF,
    "reset_sequence": RESET_SEQUENCE_DEF,
    "reset_recover": RESET_RECOVER_DEF,
}

#: Checkpoint -> (group name or ``None``, disposition).  ``None`` means the
#: checkpoint is not modelled as a runtime group in this build (unobservable or
#: non-runtime); it stays a reported gap, never a fabricated bin.
CHECKPOINT_TRACEABILITY = {
    "C-ACCEPT": ("accept", "runtime: accepted vs suppressed edge class"),
    "C-FORWARD-VALUE": (
        "value_classes",
        "runtime: value stimulus classes; DPI argument equality is a gap (Q-ENV/Q-CONFIG)",
    ),
    "C-FORWARD-COREID": (
        "coreid_classes",
        "runtime: coreid bit-pattern classes; DPI argument equality/sign are gaps",
    ),
    "C-CALL-COUNT": (
        None,
        "gap: DPI call event/count unobservable without DIFFTEST call body + endpoint",
    ),
    "C-SUPPRESS-RESET": (
        "reset_sequence",
        "runtime: reset-asserted edge history; zero-call itself is a gap",
    ),
    "C-RESET-RECOVER": (
        "reset_recover",
        "runtime: suppressed window vs first post-release edge history",
    ),
    "C-ENV-LINK": (None, "gap: no approved v_difftest_PhyFpRegState endpoint recorder (Q-ENV)"),
    "C-COREID-SIGN": (None, "deferred: Q-COREID sign semantics unresolved"),
    "C-COMPILE-GATE": (None, "gap: static macro/netlist check, not runtime sampling"),
}


@dataclass(frozen=True)
class CheckpointBinding:
    """How one checkpoint maps to coverage bins and to the observation path.

    ``group``/``points`` name the runtime bins; ``legal_stimulus``,
    ``sampling_phase``, ``valid_condition`` and ``comparison_location`` record
    where a legal sample comes from and where the independent comparison lives.
    ``status`` is ``runtime`` for sampled groups, or ``deferred``/``static``/
    ``gap`` for checkpoints that are deliberately not modelled as runtime groups.
    """

    checkpoint: str
    requirement: str
    group: str | None
    points: tuple[str, ...]
    scenarios: tuple[str, ...]
    legal_stimulus: str
    sampling_phase: str
    valid_condition: str
    comparison_location: str
    status: str


CHECKPOINT_BINDINGS = {
    "C-ACCEPT": CheckpointBinding(
        checkpoint="C-ACCEPT",
        requirement="R-ACCEPT",
        group="accept",
        points=("edge",),
        scenarios=("S-ACCEPT-SINGLE", "S-ACCEPT-RUN"),
        legal_stimulus="reset released/suppressed payload stable, one clock rising edge",
        sampling_phase="rising clock edge, single immutable input snapshot",
        valid_condition="observed reset == offered reset at the same edge",
        comparison_location="env checker: observed vs offered reset/values/coreid, then sample",
        status="runtime",
    ),
    "C-FORWARD-VALUE": CheckpointBinding(
        checkpoint="C-FORWARD-VALUE",
        requirement="R-FORWARD-VALUE",
        group="value_classes",
        points=("pattern",),
        scenarios=("S-FWD-VALUE",),
        legal_stimulus="256 distinguishable 64-bit values (all-0/all-1/unique/walk/adjacent/mixed)",
        sampling_phase="rising clock edge where the driven 256-value pattern is observed",
        valid_condition="observed 256 values == offered values at the same edge",
        comparison_location="env checker pin identity; DPI argument equality is a gap",
        status="runtime",
    ),
    "C-FORWARD-COREID": CheckpointBinding(
        checkpoint="C-FORWARD-COREID",
        requirement="R-FORWARD-COREID",
        group="coreid_classes",
        points=("pattern",),
        scenarios=("S-FWD-COREID",),
        legal_stimulus="coreid 0x00/0x01/0x55/0xaa/0x80/0xff and other values on legal edges",
        sampling_phase="rising clock edge where the driven coreid bit pattern is observed",
        valid_condition="observed coreid == offered coreid at the same edge",
        comparison_location="env checker pin identity; DPI argument equality is a gap",
        status="runtime",
    ),
    "C-CALL-COUNT": CheckpointBinding(
        checkpoint="C-CALL-COUNT",
        requirement="R-CALL-COUNT",
        group=None,
        points=(),
        scenarios=("S-CALL-COUNT",),
        legal_stimulus="mixed active and reset-suppressed rising edges with updated payload",
        sampling_phase="DPI call boundary (unobservable in this build)",
        valid_condition="call body present (DIFFTEST) and endpoint linked (Q-CONFIG/Q-ENV)",
        comparison_location="gap: no DPI call event/count to compare",
        status="gap",
    ),
    "C-SUPPRESS-RESET": CheckpointBinding(
        checkpoint="C-SUPPRESS-RESET",
        requirement="R-SUPPRESS-RESET",
        group="reset_sequence",
        points=("reset_state",),
        scenarios=("S-SUPPRESS-RESET",),
        legal_stimulus="reset=1 held across several rising edges with changing payload",
        sampling_phase="each reset=1 rising edge",
        valid_condition="observed reset == 1 at the edge",
        comparison_location="env checker reset identity; zero-call itself is a gap",
        status="runtime",
    ),
    "C-RESET-RECOVER": CheckpointBinding(
        checkpoint="C-RESET-RECOVER",
        requirement="R-RESET-RECOVER",
        group="reset_recover",
        points=("phase",),
        scenarios=("S-RESET-RECOVER",),
        legal_stimulus="reset=1 window then reset 1->0, first following rising edge",
        sampling_phase="suppressed window edges and first post-release rising edge",
        valid_condition="observed reset history matches the phase classification",
        comparison_location="env checker reset/values/coreid identity; call part is a gap",
        status="runtime",
    ),
    "C-ENV-LINK": CheckpointBinding(
        checkpoint="C-ENV-LINK",
        requirement="R-ENV-LINK",
        group=None,
        points=(),
        scenarios=("S-ENV-LINK",),
        legal_stimulus="link and instantiate the real v_difftest_PhyFpRegState endpoint",
        sampling_phase="link/elaboration result plus first call record",
        valid_condition="endpoint exists, returns void and records are readable (Q-ENV open)",
        comparison_location="gap: endpoint absent, link/record cannot be compared",
        status="gap",
    ),
    "C-COREID-SIGN": CheckpointBinding(
        checkpoint="C-COREID-SIGN",
        requirement="R-COREID-SIGN",
        group=None,
        points=(),
        scenarios=("S-COREID-SIGN",),
        legal_stimulus="coreid high bit set (0x80/0xff) on a valid edge",
        sampling_phase="consumer-side byte interpretation (Q-COREID unresolved)",
        valid_condition="no independent sign oracle yet",
        comparison_location="deferred to consumer/protocol owner",
        status="deferred",
    ),
    "C-COMPILE-GATE": CheckpointBinding(
        checkpoint="C-COMPILE-GATE",
        requirement="R-COMPILE-GATE",
        group=None,
        points=(),
        scenarios=("S-COMPILE-GATE",),
        legal_stimulus="macro combination (!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA) vs not",
        sampling_phase="static generated netlist / preprocessed product, no runtime edge",
        valid_condition="Q-CONFIG macro truth table provided",
        comparison_location="gap: static netlist review, not runtime coverage",
        status="static",
    ),
}


#: Scenario IDs declared in the accepted verification specification
#: (``behavior_matrix`` / ``scenarios``).  Bindings may reference only these.
DECLARED_SCENARIOS = frozenset(
    {
        "S-ACCEPT-SINGLE",
        "S-ACCEPT-RUN",
        "S-FWD-VALUE",
        "S-FWD-COREID",
        "S-CALL-COUNT",
        "S-SUPPRESS-RESET",
        "S-RESET-RECOVER",
        "S-ENV-LINK",
        "S-COREID-SIGN",
        "S-COMPILE-GATE",
        "S-ERROR-DOMAIN",
        "S-UPSTREAM-PRODUCE",
        "S-DPI-INTERNAL",
    }
)


@dataclass(frozen=True)
class EdgeSample:
    """One observable rising-edge sample for functional coverage.

    The environment fills this only after the checker confirms the observed
    snapshot equals the independently offered stimulus at the same edge.  It
    carries no DPI call/argument fields: those are unobservable in this build
    and must never be invented to satisfy a bin.
    """

    cycle: int
    reset: int
    enable: int
    value_pattern: int
    coreid: int
    recover_phase: int

    def as_mapping(self) -> Mapping[str, int]:
        """Flatten the observable classifications for ``CoverGroup.sample``."""

        return {
            "edge_class": EDGE_ACTIVE if int(self.enable) else EDGE_SUPPRESSED,
            "value_pattern": int(self.value_pattern),
            "coreid_class": classify_coreid(self.coreid),
            "reset_state": PRESENT if int(self.reset) else ABSENT,
            "recover_phase": int(self.recover_phase),
        }


class CoverageModel:
    """Container holding the formal coverage groups for this DUT.

    ``capture=True`` groups are registered with the runner and appear in the
    formal functional-coverage report.  Auxiliary self-check groups must use
    ``capture=False`` so their local assertions never leak into that report.
    """

    def __init__(self, prefix: str = "dut", capture: bool = True) -> None:
        if not prefix:
            raise ValueError("coverage instance prefix must not be empty")
        self.prefix = prefix
        self.capture = bool(capture)
        self.groups = {
            name: definition.instantiate(f"{prefix}.{name}", capture=self.capture)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }

    def sample_edge(self, sample: EdgeSample):
        """Sample every formal group with one observable edge classification."""

        payload = sample.as_mapping()
        samples = {}
        for name, group in self.groups.items():
            samples[name] = group.sample(payload)
        return samples

    def reset(self) -> None:
        for group in self.groups.values():
            group.reset()

    def reports(self) -> Mapping[str, Mapping[str, object]]:
        return {name: group.report() for name, group in self.groups.items()}


def build_coverage_model(prefix: str = "dut", capture: bool = True) -> CoverageModel:
    """Build a fresh formal (or auxiliary, ``capture=False``) coverage model."""

    return CoverageModel(prefix=prefix, capture=capture)


def coverage_policy_errors() -> list[str]:
    """Verify goal, hit threshold, weight, ignore/illegal and cross policy.

    Passing only proves the encoded policy matches the documented intent; it
    does not prove that any bin was reached.
    """

    errors: list[str] = []
    if COVERAGE_POLICY["crosses"]:
        errors.append("crosses are declared in policy but none are defined")
    if not CROSS_RATIONALE:
        errors.append("missing rationale for not defining a cross")
    for name, definition in FORMAL_GROUP_DEFS.items():
        if definition.goal != COVERAGE_POLICY["group_goal"]:
            errors.append(f"group {name} goal {definition.goal} != 100")
        if definition.crosses:
            errors.append(f"group {name} unexpectedly defines crosses")
        for point in definition.points:
            if point.goal != COVERAGE_POLICY["point_goal"]:
                errors.append(f"{name}.{point.name} goal {point.goal} != 100")
            if point.weight != COVERAGE_POLICY["point_weight"]:
                errors.append(f"{name}.{point.name} weight {point.weight} != 1")
            for bin_name, spec in point.bins.items():
                if spec.at_least != COVERAGE_POLICY["bin_at_least"]:
                    errors.append(
                        f"{name}.{point.name}.{bin_name} at_least {spec.at_least} != 1"
                    )
                if spec.kind is not BinKind.NORMAL:
                    errors.append(
                        f"{name}.{point.name}.{bin_name} is not a normal bin "
                        f"({spec.kind})"
                    )
    return errors


def traceability_errors() -> list[str]:
    """Return consistency errors between checkpoints and runtime groups.

    This is a bookkeeping self-check: passing it only proves the ID mapping is
    complete, not that any bin was sampled or that the design is correct.
    """

    errors: list[str] = []
    errors.extend(coverage_policy_errors())
    if set(CHECKPOINT_TRACEABILITY) != {
        "C-ACCEPT",
        "C-FORWARD-VALUE",
        "C-FORWARD-COREID",
        "C-CALL-COUNT",
        "C-SUPPRESS-RESET",
        "C-RESET-RECOVER",
        "C-ENV-LINK",
        "C-COREID-SIGN",
        "C-COMPILE-GATE",
    }:
        errors.append("checkpoint traceability does not cover the nine checkpoints")
    runtime_groups = {name for name, _ in CHECKPOINT_TRACEABILITY.values() if name}
    if runtime_groups != set(FORMAL_GROUP_DEFS):
        errors.append(
            "runtime groups do not match formal definitions: "
            f"{sorted(runtime_groups)} vs {sorted(FORMAL_GROUP_DEFS)}"
        )
    for name, definition in FORMAL_GROUP_DEFS.items():
        if not definition.points:
            errors.append(f"group {name} has no cover points")
        for point in definition.points:
            if not point.description:
                errors.append(f"group {name} point {point.name} lacks a description")

    if set(CHECKPOINT_BINDINGS) != set(CHECKPOINT_TRACEABILITY):
        errors.append("checkpoint bindings do not cover the same checkpoints as traceability")
    for checkpoint, binding in CHECKPOINT_BINDINGS.items():
        if binding.checkpoint != checkpoint:
            errors.append(f"binding key {checkpoint} disagrees with its checkpoint field")
        if not binding.scenarios:
            errors.append(f"{checkpoint} has no scenario association")
        unknown_scenarios = set(binding.scenarios) - DECLARED_SCENARIOS
        if unknown_scenarios:
            errors.append(
                f"{checkpoint} references undeclared scenarios {sorted(unknown_scenarios)}"
            )
        if binding.status not in {"runtime", "deferred", "static", "gap"}:
            errors.append(f"{checkpoint} has unknown status {binding.status!r}")
        trace_group = CHECKPOINT_TRACEABILITY.get(checkpoint, (None, ""))[0]
        if binding.group != trace_group:
            errors.append(f"{checkpoint} binding group disagrees with traceability")
        if binding.status == "runtime":
            if binding.group is None:
                errors.append(f"{checkpoint} is runtime but has no group")
            else:
                definition = FORMAL_GROUP_DEFS[binding.group]
                names = {point.name for point in definition.points}
                missing = set(binding.points) - names
                if missing:
                    errors.append(f"{checkpoint} references missing points {sorted(missing)}")
        elif binding.group is not None:
            errors.append(f"{checkpoint} is {binding.status} but still names a runtime group")
        if not binding.legal_stimulus or not binding.sampling_phase:
            errors.append(f"{checkpoint} lacks legal stimulus or sampling phase")
        if not binding.valid_condition or not binding.comparison_location:
            errors.append(f"{checkpoint} lacks a valid condition or comparison location")
    return errors
