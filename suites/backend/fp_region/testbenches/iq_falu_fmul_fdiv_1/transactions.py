"""Transaction units for the IssueQueueFaluFmulFdiv_1 environment.

These dataclasses describe what the producer drives and what the monitor
observes.  They carry identity/payload fields only; they do not read DUT
internals and do not encode an expected result.  ``EnqRequest.fields`` produces
the dotted port-field overrides consumed by ``env.bundle.encode``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


class TransactionError(ValueError):
    """A transaction field is outside the producer's legal domain."""


def _triple(values) -> tuple[int, int, int]:
    data = tuple(int(v) for v in values)
    if len(data) != 3:
        raise TransactionError("expected exactly three source values")
    return data


def _check_bits(name: str, value: int, width: int) -> None:
    """Reject values the real producer cannot encode in ``width`` bits."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionError(
            f"{name}={value} is outside the legal {width}-bit domain"
        )


@dataclass
class EnqRequest:
    """One enqueue request on an entry port (in_enq_0 / in_enq_1)."""

    fuType: int = 0
    opcode: int = 0
    src12Rev: int = 0
    srcType: tuple[int, int, int] = (0, 0, 0)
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
    psrc: tuple[int, int, int] = (0, 0, 0)
    pdest: int = 0
    srcState: tuple[int, int, int] = (0, 0, 0)
    srcLoadDependency: tuple[tuple[int, int, int], ...] = field(
        default_factory=lambda: ((0, 0, 0), (0, 0, 0), (0, 0, 0))
    )

    def __post_init__(self) -> None:
        self.srcType = _triple(self.srcType)
        self.psrc = _triple(self.psrc)
        self.srcState = _triple(self.srcState)
        deps = tuple(_triple(row) for row in self.srcLoadDependency)
        if len(deps) != 3:
            raise TransactionError("srcLoadDependency must have three rows")
        self.srcLoadDependency = deps
        self.validate()

    @classmethod
    def require_complete(cls, values: Mapping[str, Any]) -> "EnqRequest":
        """Build from a complete field set; reject unknown or missing fields."""
        expected = set(cls.__dataclass_fields__)
        provided = set(values)
        unknown = sorted(provided - expected)
        missing = sorted(expected - provided)
        if unknown:
            raise TransactionError("unknown EnqRequest field(s): " + ", ".join(unknown))
        if missing:
            raise TransactionError("missing required EnqRequest field(s): " + ", ".join(missing))
        return cls(**values)

    def validate(self) -> "EnqRequest":
        """Check every field against the real producer's port width domain."""
        _check_bits("fuType", self.fuType, 32)
        _check_bits("opcode", self.opcode, 12)
        _check_bits("src12Rev", self.src12Rev, 1)
        _check_bits("uopIdx", self.uopIdx, 3)
        _check_bits("lastUop", self.lastUop, 1)
        _check_bits("fpWen", self.fpWen, 1)
        _check_bits("frm", self.frm, 3)
        _check_bits("fflagsWen", self.fflagsWen, 1)
        _check_bits("latency", self.latency, 3)
        _check_bits("robIdx_flag", self.robIdx_flag, 1)
        _check_bits("robIdx_value", self.robIdx_value, 8)
        _check_bits("robIdx_isFormer", self.robIdx_isFormer, 1)
        _check_bits("chanelIdx", self.chanelIdx, 3)
        _check_bits("pdest", self.pdest, 8)
        for i in range(3):
            _check_bits(f"srcType_{i}", self.srcType[i], 4)
            _check_bits(f"psrc_{i}", self.psrc[i], 8)
            _check_bits(f"srcState_{i}", self.srcState[i], 1)
            for slot in range(3):
                _check_bits(
                    f"srcLoadDependency_{i}_{slot}",
                    self.srcLoadDependency[i][slot],
                    2,
                )
        return self

    def fields(self) -> dict[str, int]:
        """Dotted field overrides for the enq bundle (valid excluded)."""
        data: dict[str, int] = {
            "bits.fuType": self.fuType,
            "bits.opcode": self.opcode,
            "bits.src12Rev": self.src12Rev,
            "bits.uopIdx": self.uopIdx,
            "bits.lastUop": self.lastUop,
            "bits.fpWen": self.fpWen,
            "bits.frm": self.frm,
            "bits.fflagsWen": self.fflagsWen,
            "bits.latency": self.latency,
            "bits.robIdx.flag": self.robIdx_flag,
            "bits.robIdx.value": self.robIdx_value,
            "bits.robIdx.isFormer": self.robIdx_isFormer,
            "bits.chanelIdx": self.chanelIdx,
            "bits.pdest": self.pdest,
        }
        for i, value in enumerate(self.srcType):
            data[f"bits.srcType_{i}"] = value
        for i, value in enumerate(self.psrc):
            data[f"bits.psrc_{i}"] = value
        for i, value in enumerate(self.srcState):
            data[f"bits.srcState_{i}"] = value
        for src in range(3):
            for slot in range(3):
                data[f"bits.srcLoadDependency.load_{src}_{slot}"] = (
                    self.srcLoadDependency[src][slot]
                )
        return data


@dataclass
class FlushRequest:
    """One redirect flush request."""

    level: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> "FlushRequest":
        _check_bits("level", self.level, 1)
        _check_bits("robIdx_flag", self.robIdx_flag, 1)
        _check_bits("robIdx_value", self.robIdx_value, 8)
        _check_bits("robIdx_isFormer", self.robIdx_isFormer, 1)
        return self

    def fields(self) -> dict[str, int]:
        return {
            "bits.level": self.level,
            "bits.robIdx.flag": self.robIdx_flag,
            "bits.robIdx.value": self.robIdx_value,
            "bits.robIdx.isFormer": self.robIdx_isFormer,
        }


@dataclass
class Response:
    """One response pulse on a specific execution channel."""

    success: int = 0
    fail: int = 0
    srcCancel: tuple[int, int, int] = (0, 0, 0)

    def __post_init__(self) -> None:
        self.srcCancel = _triple(self.srcCancel)
        self.validate()

    def validate(self) -> "Response":
        _check_bits("success", self.success, 1)
        _check_bits("fail", self.fail, 1)
        for i, value in enumerate(self.srcCancel):
            _check_bits(f"srcCancel_src{i}", value, 1)
        return self

    def fields(self) -> dict[str, int]:
        data = {"success": self.success, "fail": self.fail}
        for i, value in enumerate(self.srcCancel):
            data[f"srcCancel.src{i}"] = value
        return data


@dataclass
class Wakeup:
    """One writeback wakeup event for a lane (M2/M2D1/M4)."""

    pdest: int = 0
    loadDependency: tuple[int, int, int] = (0, 0, 0)
    isLoad: int = 0

    def __post_init__(self) -> None:
        self.loadDependency = _triple(self.loadDependency)
        self.validate()

    def validate(self) -> "Wakeup":
        _check_bits("pdest", self.pdest, 8)
        _check_bits("isLoad", self.isLoad, 1)
        for i, value in enumerate(self.loadDependency):
            _check_bits(f"loadDependency_{i}", value, 2)
        return self

    def fields(self) -> dict[str, int]:
        data = {"pdest": self.pdest}
        for i, value in enumerate(self.loadDependency):
            data[f"loadDependency.load_{i}"] = value
        if self.isLoad:
            data["isLoad"] = self.isLoad
        return data


def observed_deq(snapshot: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return the deq bits sub-dictionary from a monitor snapshot."""
    return snapshot["bits"]


def flatten(prefix: str, value: Any) -> dict[str, Any]:
    """Flatten a nested monitor value to dotted keys for comparison."""
    result: dict[str, Any] = {}
    if isinstance(value, Mapping):
        for key, child in value.items():
            result.update(flatten(f"{prefix}.{key}" if prefix else str(key), child))
    else:
        result[prefix] = value
    return result
