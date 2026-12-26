"""Functional coverage package for LoadUnitS2 (S2 load pipeline stage).

Traceability: every formal CoverGroupDef name is a design behavior group id and
every CoverPointDef description carries the checkpoint id, requirement id and
claimed scenario ids.  Sampling is driven from `read_dut_snapshot(dut)`, which
reads only exported DUT pins; `LoadUnitS2CoverageRecorder.sample_cycle` keeps
the last two snapshots and calls `group.sample(fields)` on the transaction
path.  Scenario markers and expected values are never used as coverage input.

The environment monitor may call `sample_dut_cycle(dut)` once per post-edge
observation (inputs held stable for the edge just executed).  Formal groups are
created with capture=True; auxiliary self-checks instantiate the same schema or
`SELFTEST_PROBE` with capture=False so the runner's selftest capture pause does
not hide local assertions.
"""

from __future__ import annotations

from .definitions import (
    BEHAVIOR_GROUP_IDS,
    CHECKPOINT_IDS,
    FORMAL_GROUP_DEFS,
    SELFTEST_PROBE,
    STATIC_CHECKPOINTS,
)
from .derive_control import derive_control
from .derive_core import derive_core
from .snapshot import read_dut_snapshot
from .traceability import GROUP_TRACEABILITY

FORMAL_GROUPS = FORMAL_GROUP_DEFS


def derive_observation(history: tuple, curr: dict) -> dict:
    """Return per-group coverage field dictionaries from actual snapshots."""
    fields = derive_core(history, curr)
    fields.update(derive_control(history, curr))
    return fields


class LoadUnitS2CoverageRecorder:
    """Own the formal/auxiliary covergroup instances and sampling history."""

    def __init__(self, *, capture: bool = True, instance_prefix: str = "LoadUnitS2"):
        if type(capture) is not bool:
            raise TypeError("capture must be a boolean")
        self.capture = capture
        self.instance_prefix = instance_prefix
        self.groups = {
            name: definition.instantiate(f"{instance_prefix}.{name}", capture=capture)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
        self.history = ()

    def reset(self) -> None:
        self.history = ()
        for group in self.groups.values():
            group.reset()

    def reset_history(self) -> None:
        """Forget cross-snapshot history when a new DUT session starts."""
        self.history = ()

    def sample_fields(self, fields: dict) -> None:
        for name, group in self.groups.items():
            group.sample(fields[name])

    def sample_cycle(self, snapshot: dict) -> dict:
        fields = derive_observation(self.history, snapshot)
        self.sample_fields(fields)
        self.history = (self.history + (snapshot,))[-2:]
        return fields

    def sample_dut(self, dut) -> dict:
        return self.sample_cycle(read_dut_snapshot(dut))

    def report(self) -> dict:
        return {name: group.report() for name, group in self.groups.items()}

    def summary(self) -> dict:
        result = {}
        for name, group in self.groups.items():
            report = group.report()
            result[name] = {
                "instance": report["instance"],
                "samples": report["samples"],
                "coverage": report["coverage"],
                "covered": report["covered"],
                "collection_complete": report["collection_complete"],
                "has_illegal": report["has_illegal"],
                "uncovered": list(group.uncovered()),
            }
        return result


def create_selftest_recorder() -> LoadUnitS2CoverageRecorder:
    """Instantiate the full schema with capture=False for local assertions."""
    return LoadUnitS2CoverageRecorder(capture=False, instance_prefix="LoadUnitS2.selftest")


def create_selftest_probe():
    """Instantiate the auxiliary capture=False probe group."""
    return SELFTEST_PROBE.instantiate("LoadUnitS2.selftest_probe", capture=False)


_FORMAL_COVERAGE = None


def get_coverage() -> LoadUnitS2CoverageRecorder:
    """Return the process-level capture=True recorder used by real DUT tests."""
    global _FORMAL_COVERAGE
    if _FORMAL_COVERAGE is None:
        _FORMAL_COVERAGE = LoadUnitS2CoverageRecorder(capture=True, instance_prefix="LoadUnitS2")
    return _FORMAL_COVERAGE


def sample_dut_cycle(dut) -> dict:
    """Read the real DUT ports and advance all formal coverage groups one cycle."""
    return get_coverage().sample_dut(dut)


def checkpoint_point_map() -> dict:
    """Map every checkpoint id to the coverage points/static records that reference it."""
    mapping = {cp: [] for cp in CHECKPOINT_IDS}
    for name, definition in FORMAL_GROUP_DEFS.items():
        for point in definition.points:
            for checkpoint in CHECKPOINT_IDS:
                if checkpoint in point.description:
                    mapping[checkpoint].append(f"{name}.{point.name}")
    for checkpoint, description in STATIC_CHECKPOINTS.items():
        if checkpoint not in mapping:
            mapping[checkpoint] = []
        mapping[checkpoint].append("static:" + checkpoint + ":" + description[:60])
    return mapping


def missing_checkpoints() -> list:
    """Return design checkpoints not linked to a coverage point or static record."""
    return [checkpoint for checkpoint, refs in checkpoint_point_map().items() if not refs]


def traceability_problems() -> list:
    """Return internal inconsistencies in the group/checkpoint traceability table."""
    problems = []
    if set(GROUP_TRACEABILITY) != set(FORMAL_GROUP_DEFS):
        problems.append("group set mismatch")
    for group, row in GROUP_TRACEABILITY.items():
        for key in ("requirements", "checkpoints", "scenarios", "legal_stimulus",
                    "sampling_phase", "comparison_location"):
            if not row.get(key):
                problems.append(f"{group}: missing {key}")
        for checkpoint in row.get("checkpoints", ()):
            if checkpoint not in CHECKPOINT_IDS:
                problems.append(f"{group}: unknown checkpoint {checkpoint}")
    return problems
