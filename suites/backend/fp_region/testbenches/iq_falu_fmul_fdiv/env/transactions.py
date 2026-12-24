"""Transaction values for the IssueQueueFaluFmulFdiv environment.

An ``EnqRequest`` is one dispatch-level micro-op delivered on ``in_enq_N_*``.
Only fields backed by real ports are modelled; ``lastUop`` is transported but is
not an egress field (``OPEN-OBS-01``).  ``direct_payload`` is the confirmed
input-to-egress field set used by the independent checker; derived fields
(``gpRen``/``fpRen``/``vpRen``/``fmaSrc3*``/bypass*) are not asserted here.

The transaction lifecycle is deliberately explicit so tests never confuse the
producer's intent with what the DUT actually did:

``request``
    The producer offers one enqueue payload (``Env.request``/``Env.offer``).
    Offering is only the intent; it is neither acceptance nor completion.

``accept``
    The DUT latches the payload on a rising edge with ``in_enq_N_valid=1`` and
    ``~in_flush_valid``.  ``RequestOutcome.accepted`` reports it; acceptance is
    *not* an issue and *not* the end of the entry.

``response``
    Two distinct DUT-facing events:
    * egress *issue* (``out_deq_0_valid``) - the DUT responds to an accepted
      request by delivering the micro-op to the execution side;
    * writeback *response* (``in_resps_*_success/fail``) - the completion input
      consumed on a later rising edge (channel mapping stays ``OPEN-RESP-01``).

``end``
    The entry leaves the live set through a success response, fail cancel,
    flush, or reset: occupancy drops and the identity never issues again.

``EnqRequest.from_fields`` is the strict producer entry point: it rejects
unknown keys and missing identity fields instead of silently zero-filling.
Direct dataclass construction keeps the zero defaults used by the environment
self-checks; it is a value builder, not the production admission path.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .bundle import ENQ_BIT_SUFFIXES, ISSUE_DIRECT_FIELDS

__all__ = [
    "EnqRequest",
    "IllegalDispatchError",
    "IssueSample",
    "MissingFieldError",
    "REQUIRED_ENQ_FIELDS",
    "RESPONSE_CHANNELS",
    "RequestOutcome",
    "ResponseOutcome",
    "ResponseRequest",
    "TransactionFieldError",
    "UnknownFieldError",
    "WIDTHS",
]

WIDTHS: dict[str, int] = {
    "fuType": 32, "opcode": 12, "src12Rev": 1,
    "srcType_0": 4, "srcType_1": 4, "srcType_2": 4,
    "uopIdx": 3, "lastUop": 1, "fpWen": 1, "frm": 3, "fflagsWen": 1,
    "latency": 3, "robIdx_flag": 1, "robIdx_value": 8, "robIdx_isFormer": 1,
    "chanelIdx": 3, "psrc_0": 8, "psrc_1": 8, "psrc_2": 8, "pdest": 8,
    "srcState_0": 1, "srcState_1": 1, "srcState_2": 1,
}
for _src in range(3):
    for _dep in range(3):
        WIDTHS[f"srcLoadDependency_{_src}_{_dep}"] = 2

# Identity-bearing fields a real dispatch-level producer must supply; the
# remaining enqueue fields are optional and take their declared zero default.
REQUIRED_ENQ_FIELDS: tuple[str, ...] = (
    "fuType", "opcode", "robIdx_flag", "robIdx_value", "robIdx_isFormer",
    "chanelIdx", "uopIdx", "psrc_0", "psrc_1", "psrc_2", "pdest",
)

_ENQ_ALLOWED_FIELDS: frozenset[str] = frozenset(ENQ_BIT_SUFFIXES) | {"tag"}

RESPONSE_CHANNELS: tuple[str, ...] = ("is0", "is1", "ex0", "ex1")


class TransactionFieldError(ValueError):
    """A transaction carries an out-of-domain or inconsistent field value."""


class UnknownFieldError(TransactionFieldError):
    """A strict producer supplied a field that has no real DUT port."""


class MissingFieldError(TransactionFieldError):
    """A strict producer omitted a required identity field."""


class IllegalDispatchError(RuntimeError):
    """An enqueue was offered outside the legal dispatch discipline."""


@dataclass
class EnqRequest:
    """One legal enqueue payload with width-checked fields."""

    fuType: int = 0
    opcode: int = 0
    src12Rev: int = 0
    srcType_0: int = 0
    srcType_1: int = 0
    srcType_2: int = 0
    uopIdx: int = 0
    lastUop: int = 0
    fpWen: int = 0
    frm: int = 0
    fflagsWen: int = 0
    latency: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    psrc_0: int = 0
    psrc_1: int = 0
    psrc_2: int = 0
    pdest: int = 0
    srcState_0: int = 1
    srcState_1: int = 1
    srcState_2: int = 1
    srcLoadDependency_0_0: int = 0
    srcLoadDependency_0_1: int = 0
    srcLoadDependency_0_2: int = 0
    srcLoadDependency_1_0: int = 0
    srcLoadDependency_1_1: int = 0
    srcLoadDependency_1_2: int = 0
    srcLoadDependency_2_0: int = 0
    srcLoadDependency_2_1: int = 0
    srcLoadDependency_2_2: int = 0
    tag: str = field(default="", compare=False)

    def __post_init__(self) -> None:
        self.validate()

    @classmethod
    def from_fields(cls, fields: Mapping[str, int | str], /, *,
                    tag: str | None = None,
                    require: tuple[str, ...] = REQUIRED_ENQ_FIELDS) -> "EnqRequest":
        """Strictly build a request from a field mapping.

        Unknown keys are rejected with :class:`UnknownFieldError`; any field in
        ``require`` that is absent raises :class:`MissingFieldError`.  Optional
        enqueue fields default to their declared value instead of failing.
        """
        if not isinstance(fields, Mapping):
            raise TypeError(f"fields must be a mapping, got {type(fields).__name__}")
        unknown = sorted(set(fields) - _ENQ_ALLOWED_FIELDS)
        if unknown:
            raise UnknownFieldError(
                f"unknown enqueue field(s): {', '.join(unknown)}")
        missing = [name for name in require if name not in fields]
        if missing:
            raise MissingFieldError(
                f"missing required enqueue field(s): {', '.join(missing)}")
        if tag is not None and "tag" in fields:
            raise TransactionFieldError("tag supplied both positionally and in fields")
        data = {name: fields[name] for name in ENQ_BIT_SUFFIXES if name in fields}
        chosen_tag = tag if tag is not None else fields.get("tag", "")
        if chosen_tag != "" and not isinstance(chosen_tag, str):
            raise TransactionFieldError(f"tag must be str, got {chosen_tag!r}")
        return cls(**data, tag=chosen_tag)

    def validate(self) -> None:
        for name in ENQ_BIT_SUFFIXES:
            value = getattr(self, name)
            width = WIDTHS[name]
            if not isinstance(value, int) or isinstance(value, bool):
                raise TransactionFieldError(
                    f"enqueue field {name} must be int, got {value!r}")
            if value < 0 or value >= (1 << width):
                raise TransactionFieldError(
                    f"enqueue field {name}={value} does not fit {width} bits")
        if not isinstance(self.tag, str):
            raise TransactionFieldError(f"tag must be str, got {self.tag!r}")

    def as_bits(self) -> dict[str, int]:
        """Map to the enqueue bundle field names (including ``valid``)."""
        result = {"valid": 1}
        for name in ENQ_BIT_SUFFIXES:
            result[name] = getattr(self, name)
        return result

    def direct_payload(self) -> dict[str, int]:
        """Confirmed fields that egress must reproduce unchanged."""
        return {name: int(getattr(self, name)) for name in ISSUE_DIRECT_FIELDS}

    def all_sources_ready(self) -> bool:
        return bool(self.srcState_0 and self.srcState_1 and self.srcState_2)

    def rob_tag(self) -> tuple[int, int, int]:
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer)


@dataclass(frozen=True)
class IssueSample:
    """Immutable egress issue snapshot captured on one rising edge."""

    tick: int
    valid: int
    bits: dict[str, int]

    def direct_payload(self) -> dict[str, int]:
        return {name: int(self.bits[name]) for name in ISSUE_DIRECT_FIELDS}

    def replaced(self, **changes) -> "IssueSample":
        bits = dict(self.bits)
        tick = self.tick
        valid = self.valid
        for name, value in changes.items():
            if name == "valid":
                valid = value
            elif name == "tick":
                tick = value
            else:
                bits[name] = value
        return IssueSample(tick=tick, valid=valid, bits=bits)


@dataclass(frozen=True)
class RequestOutcome:
    """Result of one producer request offer (accept / mask distinction)."""

    request: EnqRequest
    slot: int
    accepted: bool
    masked: bool
    occupancy: int
    entry: object = field(default=None, compare=False)

    @property
    def event(self) -> str:
        if self.accepted:
            return "accept"
        return "mask" if self.masked else "reject"


@dataclass
class ResponseRequest:
    """One writeback response applied on a response channel.

    ``success`` releases the issued target, ``fail`` cancels it; they are
    mutually exclusive in one beat.  ``src_cancel`` carries the three 1-bit
    source-cancel indications of the same channel.  ``target`` is the tag of the
    entry the caller believes this channel addresses; the channel-to-
    ``issuedTimer`` mapping remains ``OPEN-RESP-01`` and is not assumed here.
    """

    channel: str
    success: int = 0
    fail: int = 0
    src_cancel: tuple[int, int, int] = (0, 0, 0)
    target: str = field(default="", compare=False)

    def __post_init__(self) -> None:
        if self.channel not in RESPONSE_CHANNELS:
            raise TransactionFieldError(
                f"response channel must be one of {RESPONSE_CHANNELS}, "
                f"got {self.channel!r}")
        for name in ("success", "fail"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value not in (0, 1):
                raise TransactionFieldError(
                    f"response field {name} must be 0 or 1, got {value!r}")
        if int(self.success) and int(self.fail):
            raise TransactionFieldError(
                "one response beat cannot be both success and fail")
        values = tuple(self.src_cancel)
        if len(values) != 3:
            raise TransactionFieldError(
                f"src_cancel needs 3 entries, got {len(values)}")
        for index, value in enumerate(values):
            if not isinstance(value, int) or isinstance(value, bool) or value not in (0, 1):
                raise TransactionFieldError(
                    f"src_cancel[{index}] must be 0 or 1, got {value!r}")
        self.src_cancel = values
        if not isinstance(self.target, str):
            raise TransactionFieldError(f"target must be str, got {self.target!r}")

    def as_inputs(self) -> dict[str, int]:
        """Map to the real ``in_resps_*`` input names driven for one edge."""
        mapping = {
            f"in_resps_{self.channel}_0_fail": int(self.fail),
            f"in_resps_{self.channel}_0_success": int(self.success),
        }
        for index, value in enumerate(self.src_cancel):
            mapping[f"in_resps_{self.channel}_0_srcCancel_{index}"] = int(value)
        return mapping

    def is_completion(self) -> bool:
        return bool(self.success or self.fail)


@dataclass(frozen=True)
class ResponseOutcome:
    """Observed egress occupancy around one applied writeback response."""

    channel: str
    request: ResponseRequest
    tick: int
    occupancy_before: int
    occupancy_after: int

    @property
    def occupancy_delta(self) -> int:
        return self.occupancy_after - self.occupancy_before

    @property
    def ended(self) -> bool:
        return self.occupancy_after < self.occupancy_before
