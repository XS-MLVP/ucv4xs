"""Immutable logical stimulus and per-edge obligations for RequestArb.

UID is stimulus-owned identity, not a DUT port. Task fields describe the leaf
payload bits only. Producer legality remains OPEN-PARENT-01; synthetic field
pressure must be marked as characterization in the functional scenarios.
"""

from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import ClassVar

from suites.cache.l2.testbenches.request_arb.env.bundle import MSINFO_WIDTHS, PORTS, SOURCE_PREFIX, TASK_WIDTHS


_SINK_BLOCKS = {(producer, source)
                for producer in ("MSHRCtl", "MainPipe", "GrantBuffer")
                for source in ("A", "B", "C")} | {("TXDAT", "B"), ("TXRSP", "B")}
_MSHR_BLOCKS = {"GrantBuffer", "TXDAT", "TXRSP", "TXREQ"}
_UNUSED_G_BLOCKS = {"MSHRCtl", "GrantBuffer"}
_DIRECTORY_PREFIX = "io_dirRead_s1_bits_"
_DIRECTORY_WIDTHS = {name.removeprefix(_DIRECTORY_PREFIX): width
                     for name, (_, width) in PORTS.items()
                     if name.startswith(_DIRECTORY_PREFIX)}


def _unsigned(label: str, value: int, width: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{label} requires an integer, got {value!r}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{label}: {value!r} exceeds unsigned {width} bits")


def _boolean(label: str, value: bool) -> None:
    if not isinstance(value, bool):
        raise TypeError(f"{label} requires a bool, got {value!r}")


def _uid(value: Hashable) -> None:
    if value is None:
        raise ValueError("None is reserved for no task")
    hash(value)


def _mapping(label: str, values: Mapping) -> dict:
    if not isinstance(values, Mapping):
        raise TypeError(f"{label} requires a mapping")
    return dict(values)


def _checked_fields(label: str, fields: Mapping[str, int],
                    widths: Mapping[str, int]) -> Mapping[str, int]:
    values = _mapping(label, fields)
    missing = widths.keys() - values.keys()
    extra = values.keys() - widths.keys()
    if missing or extra:
        raise ValueError(f"{label} field mismatch: missing={missing}, extra={extra}")
    for name, width in widths.items():
        _unsigned(f"{label}.{name}", values[name], width)
    return MappingProxyType(values)


def _choices(label: str, values, allowed) -> frozenset:
    if isinstance(values, (str, bytes, Mapping)):
        raise TypeError(f"{label} requires a collection of choices")
    choices = frozenset(values)
    unknown = choices - allowed
    if unknown:
        raise ValueError(f"{label} has unknown choices: {unknown}")
    return choices


@dataclass(frozen=True)
class Task:
    field_widths: ClassVar = TASK_WIDTHS

    uid: Hashable
    fields: Mapping[str, int]

    def __post_init__(self):
        _uid(self.uid)
        object.__setattr__(self, "fields", _checked_fields("Task", self.fields, TASK_WIDTHS))

    @classmethod
    def with_fields(cls, uid: Hashable, **fields: int) -> "Task":
        """Build an explicit zero-valued leaf template with selected overrides.

        The resulting complete payload is subject to the same checks as Task().
        Producer constraints on field combinations require separate evidence.
        """
        return cls(uid, dict.fromkeys(TASK_WIDTHS, 0) | fields)


@dataclass(frozen=True)
class Feedback:
    """Parent-controlled levels with explicit idle defaults.

    Block collections name logical producers. Sparse msinfo overrides use zero
    for every omitted leaf field, including the entry's valid bit.
    """

    msinfo_widths: ClassVar = MappingProxyType({"valid": 1, **MSINFO_WIDTHS})

    directory_ready: bool = True
    hint_full: bool = False
    sink_blocks: frozenset[tuple[str, str]] = frozenset()
    mshr_blocks: frozenset[str] = frozenset()
    mainpipe_g: bool = False
    unused_g: frozenset[str] = frozenset()
    a_tag: int = 0
    a_set: int = 0
    msinfo: Mapping[tuple[int, str], int] = field(default_factory=dict)
    invalid_payloads: Mapping[str, Mapping[str, int]] = field(default_factory=dict)

    def __post_init__(self):
        _boolean("Feedback.directory_ready", self.directory_ready)
        _boolean("Feedback.hint_full", self.hint_full)
        _boolean("Feedback.mainpipe_g", self.mainpipe_g)
        _unsigned("Feedback.a_tag", self.a_tag, 30)
        _unsigned("Feedback.a_set", self.a_set, 10)
        object.__setattr__(self, "sink_blocks", _choices("Feedback.sink_blocks", self.sink_blocks, _SINK_BLOCKS))
        object.__setattr__(self, "mshr_blocks", _choices("Feedback.mshr_blocks", self.mshr_blocks, _MSHR_BLOCKS))
        object.__setattr__(self, "unused_g", _choices("Feedback.unused_g", self.unused_g, _UNUSED_G_BLOCKS))
        msinfo = _mapping("Feedback.msinfo", self.msinfo)
        for key, value in msinfo.items():
            if not isinstance(key, tuple) or len(key) != 2:
                raise TypeError(f"Feedback.msinfo requires (index, field) keys, got {key!r}")
            index, name = key
            _unsigned("Feedback.msinfo index", index, 4)
            if not isinstance(name, str) or (name != "valid" and name not in MSINFO_WIDTHS):
                raise ValueError(f"Feedback.msinfo has unknown field: {name!r}")
            width = 1 if name == "valid" else MSINFO_WIDTHS[name]
            _unsigned(f"Feedback.msinfo[{index}, {name!r}]", value, width)
        object.__setattr__(self, "msinfo", MappingProxyType(msinfo))
        invalid = _mapping("Feedback.invalid_payloads", self.invalid_payloads)
        for source, fields in invalid.items():
            if source not in SOURCE_PREFIX:
                raise ValueError(f"invalid payload names unknown source: {source!r}")
            invalid[source] = _checked_fields(f"invalid {source} payload", fields, TASK_WIDTHS)
        object.__setattr__(self, "invalid_payloads", MappingProxyType(invalid))


@dataclass(frozen=True)
class ExpectedSidebands:
    """Optional local observations specified by a predetermined edge plan."""

    directory_valid: bool
    candidate: Task | None
    entrance_set: int | None = None
    directory_set: int | None = None
    addresses: tuple[tuple[int, int], ...] | None = None

    def __post_init__(self):
        _boolean("directory_valid", self.directory_valid)
        if self.candidate is not None and not isinstance(self.candidate, Task):
            raise TypeError("candidate requires a Task or None")
        for name, index in (("entrance_set", self.entrance_set), ("directory_set", self.directory_set)):
            if index is not None:
                _unsigned(name, index, 10)
        if self.addresses is not None:
            if len(self.addresses) != 4:
                raise ValueError("status requires four addresses in C/B/A/M order")
            for tag, index in self.addresses:
                _unsigned("status tag", tag, 30)
                _unsigned("status set", index, 10)


@dataclass(frozen=True)
class ExpectedCycle:
    """Caller/model-supplied local obligations for exactly one active edge.

    The scenario decides which offers must be accepted and which UID must be
    emitted before the monitor consumes the edge. Optional directory/status/
    buffer checks are supplied by the independent scenario/model as applicable.
    """

    accepted: frozenset[str] = frozenset()
    emitted: Hashable | None = None
    directory_fire: bool | None = None
    directory: Mapping[str, int] | None = None
    refill_id: int | None = None
    release_id: int | None = None
    check_buffers: bool = False
    sidebands: ExpectedSidebands | None = None

    def __post_init__(self):
        object.__setattr__(self, "accepted", _choices("ExpectedCycle.accepted", self.accepted, SOURCE_PREFIX.keys()))
        if self.emitted is not None:
            _uid(self.emitted)
        if self.directory_fire is not None:
            _boolean("ExpectedCycle.directory_fire", self.directory_fire)
        if self.directory is not None:
            directory = _checked_fields("ExpectedCycle.directory", self.directory, _DIRECTORY_WIDTHS)
            object.__setattr__(self, "directory", directory)
        for name in ("refill_id", "release_id"):
            value = getattr(self, name)
            if value is not None:
                _unsigned(f"ExpectedCycle.{name}", value, 8)
        _boolean("ExpectedCycle.check_buffers", self.check_buffers)
        if self.sidebands is not None and not isinstance(self.sidebands, ExpectedSidebands):
            raise TypeError("sidebands requires ExpectedSidebands")
