"""Transaction values for the IssueQueueVstd environment.

The dataclasses carry producer-side identity (from the driving test) so the
checker can build an independent expected value without reading DUT outputs.
Only fields that are actually routed through the real export are encoded, and
every field is checked against the frozen export width. Unknown fields, missing
required fields and out-of-domain encodings raise :class:`TransactionError`
instead of being silently zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class TransactionError(ValueError):
    """Raised when a transaction violates the frozen IssueQueueVstd contract."""


def _check_width(label, value, width):
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TransactionError("%s must be an integer, got %r" % (label, value))
    limit = 1 << width
    if value < 0 or value >= limit:
        raise TransactionError(
            "%s=%d outside legal %d-bit domain [0, %d]"
            % (label, value, width, limit - 1)
        )
    return value


def _check_allowed_fields(label, mapping, allowed, required):
    if not hasattr(mapping, "keys"):
        raise TransactionError("%s payload must be a mapping" % label)
    unknown = sorted(set(mapping) - set(allowed))
    if unknown:
        raise TransactionError(
            "%s payload has unknown field(s): %s" % (label, ", ".join(unknown))
        )
    missing = sorted(set(required) - set(mapping))
    if missing:
        raise TransactionError(
            "%s payload is missing required field(s): %s"
            % (label, ", ".join(missing))
        )


UOP_FIELDS = (
    ("fuType", 32),
    ("opcode", 12),
    ("src12Rev", 1),
    ("srcType", 4),
    ("uopIdx", 3),
    ("latency", 3),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("chanelIdx", 3),
    ("psrc", 8),
    ("pdest", 8),
    ("srcState", 1),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
)
UOP_WIDTHS = dict(UOP_FIELDS)
UOP_REQUIRED = tuple(name for name, _ in UOP_FIELDS)

ISSUE_FIELDS = (
    ("valid", 1),
    ("fuType", 32),
    ("opcode", 12),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("chanelIdx", 3),
    ("uopIdx", 3),
    ("gpRen_0", 1),
    ("fpRen_0", 1),
    ("vpRen_0", 1),
    ("psrc_0", 8),
    ("bypassDelay_0", 2),
    ("bypassSource_0_idx", 4),
    ("pdest", 8),
    ("latency", 3),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
    ("src12Rev", 1),
)
ISSUE_WIDTHS = dict(ISSUE_FIELDS)

FLUSH_FIELDS = (
    ("valid", 1),
    ("level", 1),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
)
FLUSH_WIDTHS = dict(FLUSH_FIELDS)
FLUSH_REQUIRED = tuple(name for name, _ in FLUSH_FIELDS)

RESPONSE_FIELDS = (
    ("is0_success", 1),
    ("is0_fail", 1),
    ("is1_success", 1),
    ("is1_fail", 1),
)
RESPONSE_WIDTHS = dict(RESPONSE_FIELDS)
RESPONSE_REQUIRED = tuple(name for name, _ in RESPONSE_FIELDS)

WAKEUP_KINDS = ("gp", "fp", "vp")
WAKEUP_INDEX_RANGE = {"gp": (0, 8), "fp": (0, 6), "vp": (0, 6)}
WAKEUP_PDEST_WIDTH = {"gp": 8, "fp": 8, "vp": 7}


@dataclass
class Uop:
    fuType: int = 0
    opcode: int = 0
    src12Rev: int = 0
    srcType: int = 0
    uopIdx: int = 0
    latency: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    psrc: int = 0
    pdest: int = 0
    srcState: int = 0
    sqIdx_first_flag: int = 0
    sqIdx_second_flag: int = 0
    sqIdx_value: int = 0

    def __post_init__(self):
        self.validate()

    def validate(self):
        for name, width in UOP_FIELDS:
            _check_width("Uop.%s" % name, getattr(self, name), width)
        return self

    def fields(self):
        return {name: int(getattr(self, name)) for name, _ in UOP_FIELDS}

    def enq_fields(self):
        return {
            "fuType": self.fuType,
            "opcode": self.opcode,
            "src12Rev": self.src12Rev,
            "srcType_0": self.srcType,
            "uopIdx": self.uopIdx,
            "latency": self.latency,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "chanelIdx": self.chanelIdx,
            "psrc_0": self.psrc,
            "pdest": self.pdest,
            "srcState_0": self.srcState,
            "sqIdx_first_flag": self.sqIdx_first_flag,
            "sqIdx_second_flag": self.sqIdx_second_flag,
            "sqIdx_value": self.sqIdx_value,
        }

    def issue_identity(self):
        """Independent expected identity for the issue output subset."""

        return {
            "fuType": self.fuType,
            "opcode": self.opcode,
            "src12Rev": self.src12Rev,
            "uopIdx": self.uopIdx,
            "latency": self.latency,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "chanelIdx": self.chanelIdx,
            "psrc_0": self.psrc,
            "pdest": self.pdest,
            "sqIdx_first_flag": self.sqIdx_first_flag,
            "sqIdx_second_flag": self.sqIdx_second_flag,
            "sqIdx_value": self.sqIdx_value,
        }

    @classmethod
    def from_fields(cls, mapping, require_all=True):
        """Build a uop from an explicit payload, rejecting unknown/missing keys."""

        required = UOP_REQUIRED if require_all else ()
        _check_allowed_fields("Uop", mapping, UOP_WIDTHS, required)
        return cls(**{name: int(mapping[name]) for name in mapping})


@dataclass
class FlushRequest:
    valid: int = 1
    level: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0

    def __post_init__(self):
        self.validate()

    def validate(self):
        for name, width in FLUSH_FIELDS:
            _check_width("FlushRequest.%s" % name, getattr(self, name), width)
        return self

    def fields(self):
        return {name: int(getattr(self, name)) for name, _ in FLUSH_FIELDS}

    @classmethod
    def from_fields(cls, mapping, require_all=True):
        required = FLUSH_REQUIRED if require_all else ()
        _check_allowed_fields("FlushRequest", mapping, FLUSH_WIDTHS, required)
        return cls(**{name: int(mapping[name]) for name in mapping})


@dataclass
class Response:
    is0_success: int = 0
    is0_fail: int = 0
    is1_success: int = 0
    is1_fail: int = 0

    def __post_init__(self):
        self.validate()

    def validate(self):
        for name, width in RESPONSE_FIELDS:
            _check_width("Response.%s" % name, getattr(self, name), width)
        if self.is0_success and self.is0_fail:
            raise TransactionError("Response port0 cannot be success and fail together")
        if self.is1_success and self.is1_fail:
            raise TransactionError("Response port1 cannot be success and fail together")
        return self

    def fields(self):
        return {name: int(getattr(self, name)) for name, _ in RESPONSE_FIELDS}

    @classmethod
    def from_fields(cls, mapping, require_all=True):
        required = RESPONSE_REQUIRED if require_all else ()
        _check_allowed_fields("Response", mapping, RESPONSE_WIDTHS, required)
        return cls(**{name: int(mapping[name]) for name in mapping})


@dataclass
class Wakeup:
    kind: str = "gp"
    index: int = 0
    wen: int = 1
    pdest: int = 0
    delay: int = 0

    def __post_init__(self):
        self.validate()

    def validate(self):
        if self.kind not in WAKEUP_KINDS:
            raise TransactionError(
                "Wakeup.kind=%r is not one of %s" % (self.kind, ", ".join(WAKEUP_KINDS))
            )
        low, high = WAKEUP_INDEX_RANGE[self.kind]
        if not isinstance(self.index, int) or isinstance(self.index, bool):
            raise TransactionError("Wakeup.index must be an integer")
        if self.index < low or self.index > high:
            raise TransactionError(
                "Wakeup.index=%d outside %s port range [%d, %d]"
                % (self.index, self.kind, low, high)
            )
        _check_width("Wakeup.wen", self.wen, 1)
        _check_width("Wakeup.pdest", self.pdest, WAKEUP_PDEST_WIDTH[self.kind])
        if self.kind == "gp":
            if self.delay != 0:
                raise TransactionError("gp wakeup has no delay field; delay must be 0")
        else:
            _check_width("Wakeup.delay", self.delay, 2)
        return self

    def fields(self):
        values = {"wen": int(self.wen), "pdest": int(self.pdest)}
        if self.kind != "gp":
            values["delay"] = int(self.delay)
        return values

    @classmethod
    def from_fields(cls, mapping, require_all=True):
        allowed = ("kind", "index", "wen", "pdest", "delay")
        base = ("kind", "index", "wen", "pdest")
        required = base if require_all else ()
        _check_allowed_fields("Wakeup", mapping, allowed, required)
        kind = mapping.get("kind")
        if require_all and kind in ("fp", "vp") and "delay" not in mapping:
            raise TransactionError(
                "Wakeup payload is missing required field(s): delay"
            )
        return cls(**{name: mapping[name] for name in mapping})


@dataclass
class Request:
    """A validated enqueue request before it is driven on the pins."""

    port: int
    uop: Uop
    valid: int = 1

    def __post_init__(self):
        if self.port not in (0, 1):
            raise TransactionError("Request.port must be 0 or 1, got %r" % self.port)
        if not isinstance(self.uop, Uop):
            raise TransactionError("Request.uop must be a Uop instance")
        self.uop.validate()
        _check_width("Request.valid", self.valid, 1)

    def fields(self):
        payload = dict(self.uop.enq_fields())
        payload["valid"] = int(self.valid)
        return payload


@dataclass
class Acceptance:
    """The outcome of driving one request through one accepted clock edge."""

    tick: int
    port: int
    uop: Uop
    accepted: bool
    observation: object = None


@dataclass
class IssueView:
    fields: dict = field(default_factory=dict)

    def __post_init__(self):
        if not hasattr(self.fields, "keys"):
            raise TransactionError("IssueView.fields must be a mapping")
        unknown = sorted(set(self.fields) - set(ISSUE_WIDTHS))
        if unknown:
            raise TransactionError(
                "issue snapshot has unknown field(s): %s" % ", ".join(unknown)
            )

    @property
    def valid(self):
        return int(self.fields.get("valid", 0))

    def subset(self, expected):
        missing = sorted(set(expected) - set(self.fields))
        if missing:
            raise KeyError("issue snapshot lacks fields: %s" % ", ".join(missing))
        return {key: int(self.fields[key]) for key in expected}


@dataclass
class Observation:
    tick: int
    issue: IssueView
    capacity: int
    event: object = None

    def __post_init__(self):
        if isinstance(self.tick, bool) or not isinstance(self.tick, int) or self.tick < 0:
            raise TransactionError("Observation.tick must be a non-negative integer")
        if not isinstance(self.issue, IssueView):
            raise TransactionError("Observation.issue must be an IssueView")
        _check_width("Observation.capacity", self.capacity, 1)


__all__ = [
    "Acceptance",
    "FLUSH_FIELDS",
    "FLUSH_WIDTHS",
    "FlushRequest",
    "ISSUE_FIELDS",
    "ISSUE_WIDTHS",
    "IssueView",
    "Observation",
    "RESPONSE_FIELDS",
    "RESPONSE_WIDTHS",
    "Request",
    "Response",
    "TransactionError",
    "UOP_FIELDS",
    "UOP_WIDTHS",
    "Uop",
    "WAKEUP_INDEX_RANGE",
    "WAKEUP_KINDS",
    "WAKEUP_PDEST_WIDTH",
    "Wakeup",
]
