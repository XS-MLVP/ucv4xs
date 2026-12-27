"""Stimulus records for the leaf candidate domain in the verification spec."""

from dataclasses import dataclass, fields

from suites.cache.l2.testbenches.sink_c.model import task_payload

from .coverage_snapshot import C_FIELDS, MSHR_FIELDS


def _unsigned(name, value, width):
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name}: expected unsigned {width}-bit integer, got {value!r}")


def validate_uid(uid):
    if not isinstance(uid, str) or not uid.strip():
        raise ValueError("UID must be a nonempty string")


@dataclass(frozen=True, slots=True)
class CBeat:
    opcode: int
    param: int
    size: int
    source: int
    address: int
    data: int
    corrupt: int

    def __post_init__(self):
        for name, width in C_FIELDS.items():
            _unsigned(name, getattr(self, name), width)

    def pins(self):
        return {"io_c_valid": 1, **{f"io_c_bits_{f.name}": getattr(self, f.name) for f in fields(self)}}

    def control(self):
        return self.opcode, self.param, self.size, self.source, self.address, self.corrupt


@dataclass(frozen=True, slots=True)
class MshrLevel:
    lane: int
    valid: int
    block_refill: int
    set: int
    tag: int

    def __post_init__(self):
        _unsigned("MSHR lane", self.lane, 4)
        for name, value in zip(MSHR_FIELDS, self.values()):
            _unsigned(name, value, MSHR_FIELDS[name])

    def values(self):
        return self.valid, self.block_refill, self.set, self.tag


def mshr_pins(level):
    """Zero or one advertised row, with all unused fields withdrawn."""
    return {f"io_msInfo_{lane}_{name}": value
            for lane in range(16)
            for name, value in zip(
                MSHR_FIELDS,
                level.values() if level is not None and lane == level.lane else (0, 0, 0, 0),
            )}


@dataclass(frozen=True, slots=True)
class Offer:
    """Plan identity is supplied before observing any DUT outputs."""

    uid: str
    beat: CBeat
    last: bool
    accepted: bool = True

    def __post_init__(self):
        validate_uid(self.uid)
        if not isinstance(self.beat, CBeat) or type(self.last) is not bool or type(self.accepted) is not bool:
            raise ValueError("offer requires a C beat and boolean last/accepted")


@dataclass(frozen=True, slots=True)
class Task:
    """O2 slot and O1 last beat determine the SC-TASK-FIELDS candidate."""

    uid: str
    slot: int
    last_beat: CBeat

    def __post_init__(self):
        validate_uid(self.uid)
        _unsigned("planned task slot", self.slot, 2)
        if not isinstance(self.last_beat, CBeat) or self.last_beat.opcode not in (2, 3, 6, 7):
            raise ValueError("task expects a task-class C beat")

    def payload(self):
        return task_payload(self.last_beat, self.slot)


@dataclass(frozen=True, slots=True)
class Refill:
    """An externally planned O3 lane for the UID accepted on this edge."""

    uid: str
    lane: int

    def __post_init__(self):
        validate_uid(self.uid)
        _unsigned("refill lane", self.lane, 4)


@dataclass(frozen=True, slots=True)
class TransactionProgress:
    """Checked rising-edge numbers for one leaf UID, not system delivery.

    Probe/release are N- notices; refill is E+; read is E+1+ relative
    to task handoff. A blocked offer appears in offered but not accepted.
    """

    generation: int
    uid: str
    offered: tuple[int, ...]
    accepted: tuple[int, ...]
    task_accepted: int | None
    probe_notices: tuple[int, ...]
    release_notice: int | None
    refill_notice: int | None
    read_observed: int | None
    completed: bool
    cancelled: bool
