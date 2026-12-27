"""Precompute public leaf expectations from planned inputs and explicit premises.

Scope is ``public-9b0eeb0a5`` / ``DefaultConfig`` for
``mbist/l2_slice3_pipeline`` (top ``L2Slice_3``), in raw public port units.
The 7-bit array field is an ID encoding; both 13-bit address fields are raw
port encodings rather than confirmed physical address units. Lane 0 projects
an address to its low 10 bits, while lane 1 exposes the full encoded address,
only bit 0 of an 8-bit mask, and the low 137 bits of an input word. Feedback
words are compared as unsigned 148-bit or 137-bit port words.

``project_commands`` does not infer state from DUT output: the caller supplies
the independently established eligible lanes, header history, retained payload
history and request sample for the intended post-edge or interval phase.
``sampled_return`` likewise names the pre-edge lane selected by input history,
not a DUT return tag, and reuses a prior known answer for a hold. Callers bind
the expected phase and, where relevant, the complete driven input identity.

``Basis.STRUCTURAL`` marks a candidate inferred from the public RTL structure;
``Basis.PROPERTY`` marks a fixed arithmetic/boolean identity under its stated
premises. Neither is a confirmed product contract. Command acceptance, target
completion, return validity/ownership and platform recovery remain OPEN in the
design and verification specifications.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from enum import Enum
from types import MappingProxyType

from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase
from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.bundle import PORTS
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback, unsigned


class Basis(str, Enum):
    STRUCTURAL = "structural candidate"
    PROPERTY = "independent property"


@dataclass(frozen=True)
class Expected:
    """Output comparison and optional binding to a planned sample's inputs."""

    source: str
    basis: Basis = Basis.STRUCTURAL
    lane0: Command | None = None
    lane1: Command | None = None
    ack: int | None = None
    read_word: int | None = None
    phase: Phase | None = None
    input_fields: Mapping[str, int] = field(default_factory=dict, hash=False)

    def __post_init__(self):
        if not self.source.strip() or not isinstance(self.basis, Basis):
            raise ValueError("Expected needs a source and basis")
        values = self.output_fields()
        if not values:
            raise ValueError("Expected must name at least one output")
        for name, value in values.items():
            unsigned(name, value, PORTS[name][1])

        if self.phase is not None and not isinstance(self.phase, Phase):
            raise ValueError("Expected phase must be a Phase")
        planned = dict(self.input_fields)
        for name, value in planned.items():
            if name == "clock" or name not in PORTS or not PORTS[name][0]:
                raise ValueError(
                    f"{name}: Expected input binding requires a driven pin"
                )
            unsigned(name, value, PORTS[name][1])
        object.__setattr__(self, "input_fields", MappingProxyType(planned))

    def output_fields(self):
        values = {}
        for index, lane in enumerate((self.lane0, self.lane1)):
            if lane is not None:
                if not isinstance(lane, Command):
                    raise TypeError("lane expectations require a Command vector")
                for member in fields(lane):
                    values[f"toNextPipeline_{index}_{member.name}"] = getattr(
                        lane, member.name
                    )
        if self.ack is not None:
            values["mbist_ack"] = self.ack
        if self.read_word is not None:
            values["mbist_outdata"] = self.read_word
        return MappingProxyType(values)


def project_commands(*, lanes: tuple[int, ...], header: Command, payload: Command,
                     sampled_req: int) -> tuple[Command, Command]:
    """Project explicit selection and input histories onto the two public lanes.

    The caller supplies eligible lane indices, the prior input carrying the
    selected header and operations, the input carrying the retained payload,
    and the request from the specified sampling edge. These may be different
    inputs. Use idle vectors for a reset-established empty history.
    """
    if not isinstance(lanes, tuple) or any(
        type(lane) is not int or lane not in (0, 1) for lane in lanes
    ):
        raise ValueError(
            "Command projection requires a tuple of public lane indices"
        )
    if len(set(lanes)) != len(lanes):
        raise ValueError("Command projection requires unique lane indices")
    if not isinstance(header, Command) or not isinstance(payload, Command):
        raise TypeError(
            "Command projection requires complete input Command histories"
        )
    unsigned("sampled_req", sampled_req, 1)

    selected0, selected1 = 0 in lanes, 1 in lanes
    idle = Command.idle()
    lane0 = header if selected0 else idle
    lane1 = header if selected1 else idle
    return (
        replace(
            lane0,
            req=sampled_req,
            be=payload.be,
            indata=payload.indata,
            addr=payload.addr % (1 << 10) if selected0 else 0,
            addr_rd=payload.addr_rd % (1 << 10) if selected0 else 0,
        ),
        replace(
            lane1,
            req=sampled_req,
            be=payload.be % 2,
            indata=payload.indata % (1 << 137),
            addr=payload.addr if selected1 else 0,
            addr_rd=payload.addr_rd if selected1 else 0,
        ),
    )


def live_ack(sampled_req: int, feedback: Feedback) -> int:
    """Leaf ACK truth table under the declared sampled request and live feedback."""
    if not isinstance(feedback, Feedback):
        raise TypeError("ACK expectation requires complete input Feedback")
    unsigned("sampled_req", sampled_req, 1)
    return int(sampled_req == 1 and 1 in (feedback.ack0, feedback.ack1))


def sampled_return(feedback: Feedback, *, old_lane: int | None) -> int:
    """Embed the declared old lane's input word in the unsigned upstream word.

    Use only for a declared capture. None denotes an explicitly established
    empty return source, with a zero answer. For an unknown source, omit the
    read-word expectation. For a hold, reuse the prior independently known
    answer instead of taking the current feedback.
    """
    if not isinstance(feedback, Feedback):
        raise TypeError("Return expectation requires complete input Feedback")
    if old_lane is None:
        return 0
    if type(old_lane) is not int or old_lane not in (0, 1):
        raise ValueError(
            "Return source must be public lane 0, lane 1, or explicitly empty"
        )
    return (feedback.word0, feedback.word1)[old_lane]


RESET_COMMANDS = Expected(
    "C-L2S3-RESET-CMD, fixed zero-command candidate after stable reset "
    "assertion or release",
    lane0=Command.idle(),
    lane1=Command.idle(),
    ack=0,
)
