"""Transaction types for the IssuePipeFaluFmul environment.

These describe *what the upstream issue queue offers* to the DUT and the
identity used to follow a uop through the pipeline.  Field names and widths
mirror the real ``in_is0Next_*`` port group; the driver is the only writer.

Two different events are deliberately kept apart:

* **emission** - a request object handed to the driver (``env.emit``); this only
  states an intent to drive the entry channel.
* **acceptance** - the DUT sampling ``in_is0Next_valid`` on a rising edge while
  the uop is not cancelled by a same-cycle flush (``env.accept``); the DUT has
  no ready/ack, so a held-valid single uop must be driven for exactly one edge.

The transaction layer never reads DUT outputs to build a request and never
derives an expected value from the DUT.  Out-of-domain values are rejected at
the constructor boundary instead of being silently truncated or zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Dict, Mapping, Tuple


class TransactionError(ValueError):
    """Raised when a transaction field is missing, unknown or out of domain."""


# Scalar widths of the ``in_is0Next_bits_*`` fields (see the exported RTL top).
UOP_SCALAR_WIDTHS: Mapping[str, int] = {
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "uopIdx": 3,
    "fuType": 32,
    "opcode": 12,
    "latency": 3,
    "frm": 3,
    "chanelIdx": 3,
    "fpWen": 1,
    "gpWen": 1,
    "vpWen": 1,
    "v0Wen": 1,
    "vlWen": 1,
    "fflagsWen": 1,
    "pdest": 8,
    "src12Rev": 1,
    "fmaSrc3Wait": 2,
    "fmaSrc3LoadM4": 1,
}

# ``(element width, tuple length)`` for the per-source fields.
UOP_SOURCE_WIDTHS: Mapping[str, Tuple[int, int]] = {
    "gpRen": (1, 3),
    "fpRen": (1, 3),
    "vpRen": (1, 3),
    "psrc": (8, 3),
    "bypassDelay": (2, 3),
    "bypassSource": (4, 3),
    "rd_data": (64, 3),
}

UOP_LOAD_DEPENDENCY_WIDTH = 2


def _check_scalar(name: str, value, width: int) -> None:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TransactionError(
            "%s must be an int, got %r" % (name, type(value).__name__)
        )
    if value < 0 or value >= (1 << width):
        raise TransactionError(
            "%s=%r is out of domain for a %d-bit field" % (name, value, width)
        )


def _check_tuple(name: str, value, element_width: int, length: int) -> None:
    if not isinstance(value, tuple):
        raise TransactionError(
            "%s must be a tuple of %d ints, got %r" % (name, length, type(value).__name__)
        )
    if len(value) != length:
        raise TransactionError(
            "%s must have exactly %d elements, got %d" % (name, length, len(value))
        )
    for index, element in enumerate(value):
        _check_scalar("%s[%d]" % (name, index), element, element_width)


@dataclass(frozen=True)
class Uop:
    """One FALU/FMUL uop offered on the ``issue.is0`` entry channel."""

    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    uopIdx: int = 0
    fuType: int = 0
    opcode: int = 0
    latency: int = 2
    frm: int = 0
    chanelIdx: int = 0
    fpWen: int = 1
    gpWen: int = 0
    vpWen: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    fflagsWen: int = 0
    pdest: int = 0
    src12Rev: int = 0
    fmaSrc3Wait: int = 0
    fmaSrc3LoadM4: int = 0
    gpRen: Tuple[int, int, int] = (0, 0, 0)
    fpRen: Tuple[int, int, int] = (1, 1, 1)
    vpRen: Tuple[int, int, int] = (0, 0, 0)
    psrc: Tuple[int, int, int] = (0, 0, 0)
    bypassDelay: Tuple[int, int, int] = (0, 0, 0)
    bypassSource: Tuple[int, int, int] = (0, 0, 0)
    loadDependency: Tuple[Tuple[int, int, int], ...] = ((0, 0, 0),) * 3
    rd_data: Tuple[int, int, int] = (0, 0, 0)

    # Field-name sets are declared as ClassVar so they are not dataclass fields.
    SCALAR_FIELDS: ClassVar[Tuple[str, ...]] = tuple(UOP_SCALAR_WIDTHS)
    SOURCE_FIELDS: ClassVar[Tuple[str, ...]] = tuple(UOP_SOURCE_WIDTHS)

    def __post_init__(self) -> None:
        for name, width in UOP_SCALAR_WIDTHS.items():
            _check_scalar(name, getattr(self, name), width)
        for name, (element_width, length) in UOP_SOURCE_WIDTHS.items():
            _check_tuple(name, getattr(self, name), element_width, length)
        if not isinstance(self.loadDependency, tuple) or len(self.loadDependency) != 3:
            raise TransactionError(
                "loadDependency must be a tuple of 3 triples, got %r"
                % (type(self.loadDependency).__name__,)
            )
        for branch, triple in enumerate(self.loadDependency):
            _check_tuple(
                "loadDependency[%d]" % branch,
                triple,
                UOP_LOAD_DEPENDENCY_WIDTH,
                3,
            )

    def identity(self) -> Tuple[int, int, int, int]:
        """Stable key used to follow this uop across pipeline stages."""
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer, self.uopIdx)

    def validate(self) -> "Uop":
        """Re-run the domain checks (used by the driver on the way out)."""
        self.__post_init__()
        return self


@dataclass(frozen=True)
class Flush:
    """Backend redirect used to cancel in-flight uops.

    Only the fields consumed by this layer's cancel decision are modelled; the
    remaining flush payload is out of domain for FALU/FMUL issue and is held at
    its idle zero level by the driver.
    """

    valid: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    level: int = 0
    isFromLoad: int = 0
    isMisPred: int = 0
    interrupt: int = 0

    def __post_init__(self) -> None:
        for name, width in (
            ("valid", 1),
            ("robIdx_flag", 1),
            ("robIdx_value", 8),
            ("robIdx_isFormer", 1),
            ("level", 1),
            ("isFromLoad", 1),
            ("isMisPred", 1),
            ("interrupt", 1),
        ):
            _check_scalar(name, getattr(self, name), width)


@dataclass(frozen=True)
class M2Writeback:
    """One slot of the upstream M2 writeback vector consumed by the DUT."""

    wen: int = 0
    pdest: int = 0
    loadDependency: Tuple[int, int, int] = (0, 0, 0)

    def __post_init__(self) -> None:
        _check_scalar("wen", self.wen, 1)
        _check_scalar("pdest", self.pdest, 8)
        _check_tuple("loadDependency", self.loadDependency, 2, 3)


def falu_uop(rob_value: int, *, pdest: int = 0, latency: int = 2,
             rd_data: Tuple[int, int, int] = (0x1111, 0x2222, 0x3333),
             **overrides) -> Uop:
    """Build a legal FALU-class uop for the environment self-checks.

    The default is the *minimal legal transaction* used by the basic API tests:
    one FALU uop (``fuType=0``), latency 2, ``fpWen=1`` writing ``pdest``, a
    distinct ``robIdx``/``uopIdx`` identity, no wait/load-M4 and no flush.  The
    values are deliberately distinguishable so a driver/monitor/checker wiring
    mistake is observable.  This is a transaction helper, not a model of the
    DUT result.
    """
    base: Dict[str, int] = dict(
        robIdx_flag=0,
        robIdx_value=rob_value,
        robIdx_isFormer=0,
        uopIdx=0,
        fuType=0,
        opcode=0,
        latency=latency,
        frm=0,
        fpWen=1,
        pdest=pdest,
        fpRen=(1, 1, 1),
        bypassDelay=(0, 0, 0),
        bypassSource=(0, 0, 0),
        rd_data=rd_data,
    )
    base.update(overrides)
    return Uop(**base)


__all__ = [
    "Flush",
    "M2Writeback",
    "TransactionError",
    "Uop",
    "falu_uop",
]
