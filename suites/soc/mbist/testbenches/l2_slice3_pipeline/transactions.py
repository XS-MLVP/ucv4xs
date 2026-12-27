"""Complete leaf-level MBIST vectors in raw port units.

These vectors describe diagnostic stimulus, including width-valid pressure
cases. Product legality and target acceptance require separate contracts.
"""

from collections.abc import Mapping
from dataclasses import dataclass, fields


def unsigned(name, value, width):
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name}: {value!r} does not fit {width} unsigned bits")


def _from_mapping(vector_type, values):
    if not isinstance(values, Mapping):
        raise TypeError(f"{vector_type.__name__} requires a complete mapping")
    values = dict(values)
    names = {field.name for field in fields(vector_type)}
    missing = names - values.keys()
    unknown = values.keys() - names
    if missing or unknown:
        raise ValueError(
            f"{vector_type.__name__} mapping: missing={sorted(missing)}, "
            f"unknown={sorted(map(repr, unknown))}"
        )
    return vector_type(**values)


@dataclass(frozen=True)
class Command:
    """All nine controller levels. Both addresses are raw encoded port values."""

    array: int
    all: int
    req: int
    writeen: int
    be: int
    addr: int
    indata: int
    readen: int
    addr_rd: int

    def __post_init__(self):
        for name, width in (
            ("array", 7), ("all", 1), ("req", 1), ("writeen", 1),
            ("be", 8), ("addr", 13), ("indata", 148),
            ("readen", 1), ("addr_rd", 13),
        ):
            unsigned(name, getattr(self, name), width)

    @classmethod
    def idle(cls):
        """Explicit zero vector. Use dataclasses.replace to vary named levels."""
        return cls(
            array=0, all=0, req=0, writeen=0, be=0, addr=0,
            indata=0, readen=0, addr_rd=0,
        )

    @classmethod
    def from_mapping(cls, values):
        """Copy all named levels and reject missing or unknown keys."""
        return _from_mapping(cls, values)


@dataclass(frozen=True)
class Feedback:
    """Both independent target ACK levels and complete read words."""

    ack0: int
    ack1: int
    word0: int
    word1: int

    def __post_init__(self):
        unsigned("ack0", self.ack0, 1)
        unsigned("ack1", self.ack1, 1)
        unsigned("word0", self.word0, 148)
        unsigned("word1", self.word1, 137)

    @classmethod
    def idle(cls):
        """Explicit zero feedback on both targets."""
        return cls(ack0=0, ack1=0, word0=0, word1=0)

    @classmethod
    def from_mapping(cls, values):
        """Copy both target vectors and reject missing or unknown keys."""
        return _from_mapping(cls, values)


def input_levels(command: Command, feedback: Feedback, reset: int) -> dict[str, int]:
    """Encode a planned or driven complete leaf vector in public pin coordinates."""
    unsigned("reset", reset, 1)
    return {
        "reset": reset,
        **{
            f"mbist_{member.name}": getattr(command, member.name)
            for member in fields(Command)
        },
        "toNextPipeline_0_ack": feedback.ack0,
        "toNextPipeline_1_ack": feedback.ack1,
        "toNextPipeline_0_outdata": feedback.word0,
        "toNextPipeline_1_outdata": feedback.word1,
    }
