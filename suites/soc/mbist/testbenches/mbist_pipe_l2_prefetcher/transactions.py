"""Encoded MBIST inputs and stable DUT observations.

Addresses and array codes are unsigned interface encodings. Their legal
producer histories, address units and target effects are contract inputs.
"""

from dataclasses import dataclass
from enum import Enum

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import LANES, WIDTHS


def check_unsigned(field, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{field} requires an unsigned {width}-bit integer, got {value!r}")


class ProducerContractUnavailable(RuntimeError):
    """The pinned baseline lacks the contract needed to issue a product transaction."""


@dataclass(frozen=True, slots=True)
class Command:
    """All nine command port levels, with unsigned width checks at construction.

    The mandatory constructor fields reject unknown and missing arguments.
    Encodable codes, control combinations and payloads still require producer
    permission and an authorized history before use as functional transactions.
    """

    request: int
    broadcast: int
    array_code: int
    read_enable: int
    write_enable: int
    write_address: int
    read_address: int
    write_mask: int
    write_data: int

    def __post_init__(self):
        for name, width in (
            ("request", 1), ("broadcast", 1), ("array_code", 5),
            ("read_enable", 1), ("write_enable", 1), ("write_address", 9),
            ("read_address", 9), ("write_mask", 64), ("write_data", 256),
        ):
            check_unsigned(name, getattr(self, name), width)

    @classmethod
    def idle(cls):
        """Explicit bootstrap/withdrawal levels, including dependent fields."""
        return cls(0, 0, 0, 0, 0, 0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class LaneReturn:
    lane: int
    data: int

    def __post_init__(self):
        if type(self.lane) is not int or self.lane not in LANES:
            raise ValueError(f"unknown physical lane {self.lane!r}")
        check_unsigned(f"lane {self.lane} return", self.data, WIDTHS[self.lane][1])


class Phase(Enum):
    STABLE = "stable"
    RISING = "rising"
    COMMAND = "command-between-edges"
    RETURNS = "returns-between-edges"
    RESET_ASSERT = "reset-assert"
    RESET_HOLD = "reset-hold-edge"
    RESET_RELEASE = "reset-release"
    FIRST_EDGE = "first-edge-after-release"


@dataclass(frozen=True, slots=True)
class LaneSignals:
    lane: int
    write_address: int
    read_address: int
    write_data: int
    write_mask: int
    read_enable: int
    write_enable: int
    return_data: int
    ack: int
    selected: int
    array_code: int


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Raw port levels. Ack and read_data carry no acceptance or validity claim."""

    clock: int
    reset: int
    command: Command
    ack: int
    read_data: int
    lanes: tuple[LaneSignals, ...]


@dataclass(frozen=True, slots=True)
class Observation:
    """A local before/after pair indexed by observation and rising edge."""

    index: int
    edge_index: int
    phase: Phase
    before: Snapshot
    after: Snapshot
