"""Arbiter coverage for the settled, two-state leaf characterization.

The monitor freezes one observation per sample. After the scoreboard completes
its applicable comparisons on that observation, it passes a CheckedSample to
ArbiterCoverage.sample_checked. There is no pin binding or second sampling path.
The verification spec supplies scenario witnesses and separate completion checks.

Checkpoint evidence outside per-bin comparisons:
* CK-COVER (S-COVER) owns qualification and report reconciliation. The local
  qualification tests use synthetic records. The live path is monitor snapshot,
  scoreboard comparison, then sample_checked on the same observation.
* CK-BIND (S-BIND) belongs to the environment. Check the native port inventory
  and full-width settled readbacks before relying on monitor observations.
* CK-CAPACITY (S-HISTORY) compares complete outputs at identical current inputs
  after different histories. The scenario owns equality and absence of replay.
* CK-SERVICE-PROBE (S-REPLENISH, S-SERVICE-CONTROL) checks the ordered UID prefix,
  first eligible release, and idle tail in the scenario ledger. CK-PREEMPT
  receipts on stalls attest only to its stall comparisons. The same scenario
  separately checks release order and completion.
* CK-CHI-OPEN (S-CHI) needs approved DAT encoding and endpoint semantics.
* CK-FAIR-OPEN (S-FAIR) needs an approved traffic, readiness and service policy.
* CK-STABILITY-OPEN (S-STABILITY) needs the real consumer hold contract and cut.
* CK-CONTRACT-OPEN (S-CONTRACT) needs an independent baseline contract.
* CK-VERIFY-OPEN (S-SIGNOFF) needs run-bound closure evidence and approvals.

These dispositions follow the checkpoints and scenarios in
``docs/spec/design/arbiter.md`` and ``docs/spec/verification/arbiter.md``.
Settled leaf bins carry no closure credit for those five OPENs.
"""

from dataclasses import dataclass
from itertools import combinations, product

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff

# Retain the existing coverage-module imports for callers of the shared schema.
from suites.cache.l2.testbenches.arbiter.transactions import FIELD_INDEX, FIELD_WIDTHS, LANES, Payload, SampleKind


FULL_MASK = (1 << len(LANES)) - 1
READY = (0, 1)
DATA_MODES = ("zero", "one", "alternating", "walking_bit")
SIDEBAND_MODES = (
    *(f"respErr={value}" for value in range(4)),
    *(f"poison={value}" for value in range(16)),
    *(f"dataCheck={mode}" for mode in ("zero", "one", "walking_bit")),
)


COVERAGE_CHECKPOINT = "CK-COVER"

# Scenario-owned evidence. These checkpoints are deliberately absent from the
# sampler's receipt requirements because they are not per-record comparisons.
SEPARATE_CHECKPOINT_WITNESSES = (
    ("CK-BIND", ("S-BIND",)),
    ("CK-CAPACITY", ("S-HISTORY",)),
    ("CK-SERVICE-PROBE", ("S-REPLENISH", "S-SERVICE-CONTROL")),
    ("CK-CHI-OPEN", ("S-CHI",)),
    ("CK-FAIR-OPEN", ("S-FAIR",)),
    ("CK-STABILITY-OPEN", ("S-STABILITY",)),
    ("CK-CONTRACT-OPEN", ("S-CONTRACT",)),
    ("CK-VERIFY-OPEN", ("S-SIGNOFF",)),
)

# The comparison receipts attest to the design checkpoint as scoped to this
# observation. CK-ACCEPT includes UID matching in histories, and both physical
# boundary predicates in every class. CK-API includes known input/readback,
# settlement, applicable held-offer and consumer-accounting checks.
COMMON = ("CK-API", "CK-SELECT", "CK-READY", "CK-ACCEPT")
VALID = (*COMMON, "CK-PAYLOAD")
EMPTY = (*COMMON, "CK-EMPTY")
PREEMPT = (*VALID, "CK-PREEMPT")


def _key(*parts):
    return "/".join(map(str, parts))


def _qualify_points(**points):
    return {**points, **{f"has_{name}": key is not None for name, key in points.items()}}


def _point(name, rows, scenarios, checks, observation):
    # A composite bin represents one exact cross cell. Enumerating cells here
    # keeps impossible low-index/concurrency combinations out of the goal.
    return CoverPointDef(
        name, {_key(*row): Bin.values(_key(*row)) for row in rows},
        iff=Iff(f"has_{name}"),
        description=(f"{COVERAGE_CHECKPOINT} | {', '.join(scenarios)} | "
                     f"{', '.join(checks)} | {observation}"),
    )


NORMAL = CoverGroupDef("COV-NORMAL", (
    _point("winner_field_mode", product(LANES, FIELD_INDEX, DATA_MODES),
           ("S-SINGLE", "S-PAYLOAD"), VALID,
           "Designated shared accept of a checked UID, full DAT and directed field mode"),
))

PAIR_AND_FULL_MASKS = tuple((1 << a) | (1 << b) for a, b in combinations(LANES, 2)) + (FULL_MASK,)
BOUNDARY = CoverGroupDef("COV-BOUNDARY", (
    _point("mask_ready", ((f"{mask:04x}", ready) for mask, ready in product(PAIR_AND_FULL_MASKS, READY)),
           ("S-CONTEND",), VALID, "Exact pair or full mask on checked stall or designated accept"),
    _point("count_lowest_ready", ((count, lowest, ready)
           for count in range(1, 17) for lowest in range(17 - count) for ready in READY),
           ("S-SINGLE", "S-CONTEND"), VALID, "Feasible contention on checked stall or designated accept"),
    _point("old_new", ((old, new) for new, old in combinations(LANES, 2)),
           ("S-PREEMPT", "S-NONPREEMPT"), PREEMPT,
           "Two adjacent checked stalls with a marked higher-priority arrival and old offer held"),
))

EMPTY_GROUP = CoverGroupDef("COV-EMPTY", (
    _point("idle_ready", ((ready,) for ready in READY), ("S-IDLE", "S-TRANSITION"),
           EMPTY, "Input-zero sample with checked current raw lane-15 tuple and zero accepts"),
    _point("raw_change_ready", ((ready,) for ready in READY), ("S-IDLE",), EMPTY,
           "Adjacent idle samples at the same ready with two marked, fully changed lane-15 tuples"),
    _point("empty_ready_direction", product(READY, ("empty_to_valid", "valid_to_empty")),
           ("S-TRANSITION",), (*EMPTY, "CK-PAYLOAD"),
           "Adjacent checked idle and designated accept endpoints, indexed by empty-side ready"),
))

ERROR = CoverGroupDef("COV-ERROR", (
    _point("winner_sideband_ready", product(LANES, SIDEBAND_MODES, READY),
           ("S-PAYLOAD",), VALID, "Checked valid raw-bit forwarding at either ready value"),
))


def _is_in_width(value, width):
    return type(value) is int and 0 <= value < 1 << width


def _known_payload(payload):
    return len(payload) == len(FIELD_WIDTHS) and all(
        _is_in_width(value, width) for value, (_, width) in zip(payload, FIELD_WIDTHS)
    )


@dataclass(frozen=True, slots=True)
class SettledObservation:
    """Simultaneously read input and output pins, copied from the monitor.

    ``sequence`` increases across all observations sent to a sampler. ``series``
    identifies one coherent sequence of adjacent observations, such as one hold
    history or one deliberately paired idle probe. Increment it at boundaries.
    """

    sequence: int
    series: int
    settled: bool
    valid_mask: int
    ready: int
    lane_payloads: tuple[Payload, ...]
    ingress_ready_mask: int
    out_valid: int
    out_payload: Payload

    def __post_init__(self):
        object.__setattr__(self, "lane_payloads", tuple(tuple(bits) for bits in self.lane_payloads))
        object.__setattr__(self, "out_payload", tuple(self.out_payload))

    def known(self):
        return (
            self.settled is True
            and _is_in_width(self.valid_mask, 16)
            and _is_in_width(self.ready, 1)
            and _is_in_width(self.ingress_ready_mask, 16)
            and _is_in_width(self.out_valid, 1)
            and len(self.lane_payloads) == len(LANES)
            and all(map(_known_payload, self.lane_payloads))
            and _known_payload(self.out_payload)
        )


@dataclass(frozen=True, slots=True)
class FieldProbe:
    """Directed field and mode attached to the sampled offer by the stimulus."""

    field: str
    mode: str


@dataclass(frozen=True, slots=True)
class CheckedSample:
    """Immutable comparison results for precisely one observation.

    Comparisons are ``(checkpoint_id, passed)`` pairs. The scoreboard includes
    each applicable checkpoint only after it compares. Missing, false, or
    duplicate receipts cannot stand in for a passed comparison. A history
    accept carries the UID matched by that comparison. FieldProbe records the
    directed test intent. The sampler verifies the bit pattern in the checked
    output, which matters when a narrow field represents several modes.
    """

    observation: SettledObservation
    kind: SampleKind
    comparisons: tuple[tuple[str, bool], ...]
    accepted_uid: int | str | None = None
    field_probe: FieldProbe | None = None

    def __post_init__(self):
        object.__setattr__(self, "comparisons", tuple(tuple(pair) for pair in self.comparisons))

    def passed(self, required):
        checks = dict(self.comparisons)
        return (len(checks) == len(self.comparisons) and
                all(result is True for result in checks.values()) and
                checks.keys() >= set(required))


def _winner(mask):
    return (mask & -mask).bit_length() - 1


def _matches_mode(value, width, mode):
    if mode == "zero":
        return value == 0
    if mode == "one":
        return value == (1 << width) - 1
    if mode == "alternating":
        even = sum(1 << bit for bit in range(0, width, 2))
        return value in (even, even ^ ((1 << width) - 1))
    return mode == "walking_bit" and value.bit_count() == 1


def _sidebands(payload):
    yield f"respErr={payload[FIELD_INDEX['respErr']]}"
    yield f"poison={payload[FIELD_INDEX['poison']]}"
    value = payload[FIELD_INDEX["dataCheck"]]
    for mode in ("zero", "one", "walking_bit"):
        if _matches_mode(value, 32, mode):
            yield f"dataCheck={mode}"


def _designated_accept(record):
    observed = record.observation
    if record.kind is not SampleKind.HISTORY or record.accepted_uid is None or not observed.valid_mask:
        return False
    return (observed.ready == observed.out_valid == 1 and
            observed.valid_mask & observed.ingress_ready_mask == 1 << _winner(observed.valid_mask))


def _held(previous, current):
    """Verify continuity of previously pending producer lanes across two reports."""
    pending = previous.valid_mask & ~previous.ingress_ready_mask
    return pending & current.valid_mask == pending and all(
        previous.lane_payloads[lane] == current.lane_payloads[lane]
        for lane in LANES if pending & (1 << lane)
    )


def _preemption(previous, current):
    before, after = previous.observation, current.observation
    if (previous.kind is not SampleKind.HISTORY or current.kind is not SampleKind.HISTORY
            or before.ready or after.ready or before.valid_mask.bit_count() != 1
            or after.valid_mask.bit_count() != 2
            or not previous.passed(PREEMPT) or not current.passed(PREEMPT)):
        return None
    old, new = _winner(before.valid_mask), _winner(after.valid_mask)
    if new < old and _held(before, after) and before.out_payload != after.out_payload:
        return _key(old, new)
    return None


class ArbiterCoverage:
    """Own the Toffee group instances and consume checked samples in order.

    Use one instance per test/checker. Use capture=False for harness selftests.
    Send excluded observations, or leave a sequence gap, to break adjacency.
    The observation series and sequence must originate at the monitor.
    """

    def __init__(self, *, capture=True):
        self._groups = {name: definition.instantiate(name, capture=capture) for name, definition in (
            ("COV-NORMAL", NORMAL), ("COV-BOUNDARY", BOUNDARY),
            ("COV-EMPTY", EMPTY_GROUP), ("COV-ERROR", ERROR),
        )}
        self._previous = None
        self._last_sequence = -1

    def reports(self):
        return {name: group.report() for name, group in self._groups.items()}

    def sample_checked(self, record: CheckedSample):
        """Sample only with the passed comparisons for this immutable record."""
        observed = record.observation
        if observed.sequence <= self._last_sequence:
            return
        self._last_sequence = observed.sequence
        previous, self._previous = self._previous, None
        if previous is not None and (
            previous.observation.series != observed.series
            or previous.observation.sequence + 1 != observed.sequence
            or previous.kind is not record.kind
        ):
            previous = None

        if record.kind not in (SampleKind.SNAPSHOT, SampleKind.HISTORY) or not observed.known():
            return
        valid = bool(observed.valid_mask)
        if not record.passed(VALID if valid else EMPTY):
            return
        if (previous is not None and record.kind is SampleKind.HISTORY
                and not _held(previous.observation, observed)):
            return
        self._previous = record

        if valid:
            self._sample_valid(record, previous)
        else:
            self._sample_idle(record, previous)

        if previous is not None and bool(previous.observation.valid_mask) != valid:
            idle, active = (previous, record) if valid else (record, previous)
            if active.observation.valid_mask.bit_count() == 1 and _designated_accept(active):
                direction = "empty_to_valid" if valid else "valid_to_empty"
                self._sample_empty(empty_ready_direction=_key(idle.observation.ready, direction))

    def _sample_empty(self, *, idle_ready=None, raw_change_ready=None, empty_ready_direction=None):
        self._groups["COV-EMPTY"].sample(_qualify_points(
            idle_ready=idle_ready, raw_change_ready=raw_change_ready,
            empty_ready_direction=empty_ready_direction,
        ))

    def _sample_valid(self, record, previous):
        observed = record.observation
        mask, ready = observed.valid_mask, observed.ready
        winner, count = _winner(mask), mask.bit_count()
        accepted = _designated_accept(record)
        probe = record.field_probe
        if accepted and probe is not None and probe.field in FIELD_INDEX:
            index = FIELD_INDEX[probe.field]
            if _matches_mode(observed.out_payload[index], FIELD_WIDTHS[index][1], probe.mode):
                self._groups["COV-NORMAL"].sample(_qualify_points(
                    winner_field_mode=_key(winner, probe.field, probe.mode),
                ))

        stalled = observed.out_valid == 1 and ready == 0 and observed.ingress_ready_mask == 0
        if accepted or stalled:
            self._groups["COV-BOUNDARY"].sample(_qualify_points(
                count_lowest_ready=_key(count, winner, ready),
                mask_ready=_key(f"{mask:04x}", ready) if count in (2, 16) else None,
                old_new=_preemption(previous, record) if previous is not None else None,
            ))

        if observed.out_valid == 1:
            for sideband in _sidebands(observed.out_payload):
                self._groups["COV-ERROR"].sample(_qualify_points(
                    winner_sideband_ready=_key(winner, sideband, ready),
                ))

    def _sample_idle(self, record, previous):
        observed = record.observation
        points = {"idle_ready": _key(observed.ready)}
        if previous is not None:
            before = previous.observation
            if (before.valid_mask == 0 and before.ready == observed.ready
                    and any(before.out_payload) and any(observed.out_payload)
                    and all(old != new for old, new in zip(before.out_payload, observed.out_payload))):
                points["raw_change_ready"] = _key(observed.ready)
        self._sample_empty(**points)
