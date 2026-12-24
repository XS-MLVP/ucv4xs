"""Immutable transaction types and the legal-domain boundary for IssuePipeVstd_1.

A frame is the full per-cycle value of every input channel.  Driving the same
frame for several cycles models a persistent producer; ``valid`` is the only
implicit-acceptance control (the DUT has no ``ready``).  Snapshots are frozen
copies of every output channel taken on one clock rising edge so the checker
sees a single consistent view of all channels.

Legal-domain policy
-------------------
The producer/consumer split is fixed by ``docs/spec/design/IssuePipeVstd_1.md``
and the confirmed source ``IssuePipeVstd_1_RTL/IssuePipeVstd_1.md``:

* every field has an exact exported width and is validated at construction;
* unknown keys, missing required keys and structural mismatches raise instead
  of being ignored or zero-filled (:class:`TransactionContractError`);
* fields whose semantics is out of this layer's domain (``psrc``/``pdest`` bit
  7, flush payloads other than ``valid``/``level``/``robIdx`` and the dead
  write-enable inputs) are still accepted as legal producer bytes; the oracle
  helpers below only predict the low bits this layer actually consumes.

The request lifecycle is kept explicit elsewhere: a :class:`Uop` is the payload
of a *request emission*, ``issue0.valid`` is *implicitly accepted* on the next
rising edge, a :class:`CompletionEvent` is the ex0 *response*, and
:class:`TransactionHandle` records the remaining completion obligation.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Mapping


# ---------------------------------------------------------------------------
# Contract errors (raised at the constructor / API boundary, never swallowed)
# ---------------------------------------------------------------------------
class TransactionContractError(ValueError):
    """Base class for a violation of the IssuePipeVstd_1 transaction contract."""


class UnknownFieldError(TransactionContractError):
    """A mapping supplies a field/channel the transaction type does not define."""


class MissingFieldError(TransactionContractError):
    """A required field or input channel is absent; it is never zero-filled."""


class FieldRangeError(TransactionContractError):
    """A field value does not fit its exported width or allowed domain."""


class IllegalCombinationError(TransactionContractError):
    """Structurally inconsistent field combination (for example a short bus)."""


class ResponseTimeoutError(RuntimeError):
    """No completion response appeared inside the bounded observation window."""


# ---------------------------------------------------------------------------
# Field widths taken from the exported native pins (env/bundle.py).
# ---------------------------------------------------------------------------
UOP_FIELD_WIDTHS = MappingProxyType({
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "fuType": 32,
    "opcode": 12,
    "chanelIdx": 3,
    "uopIdx": 3,
    "gpRen_0": 1,
    "fpRen_0": 1,
    "vpRen_0": 1,
    "psrc_0": 8,
    "bypassDelay_0": 2,
    "bypassSource_0_idx": 4,
    "gpWen": 1,
    "fpWen": 1,
    "vpWen": 1,
    "pdest": 8,
    "v0Wen": 1,
    "vlWen": 1,
    "latency": 3,
    "sqIdx_first_flag": 1,
    "sqIdx_second_flag": 1,
    "sqIdx_value": 6,
    "src12Rev": 1,
})

FLUSH_FIELD_WIDTHS = MappingProxyType({
    "valid": 1,
    "level": 1,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
})

IS0_CTRL_FIELD_WIDTHS = MappingProxyType({
    "rd_fail": 1,
    "wt_fail": 1,
    "ld_cancel": 1,
})

WRITEBACK_GROUPS = ("vpM1", "vpW0", "vpW1")
WRITEBACK_CHANNELS = 7
VECTOR_WIDTH = 128


def _checked_int(kind: str, name: str, value, width: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise FieldRangeError(
            f"{kind}.{name} must be an int, got {type(value).__name__}"
        )
    limit = 1 << width
    if value < 0 or value >= limit:
        raise FieldRangeError(
            f"{kind}.{name}={value} outside the {width}-bit field [0, {limit - 1}]"
        )
    return value


def _checked_tuple_widths(kind: str, values, width: int) -> tuple[int, ...]:
    item = tuple(values)
    if len(item) != WRITEBACK_CHANNELS:
        raise IllegalCombinationError(
            f"{kind} must have exactly {WRITEBACK_CHANNELS} channels, got {len(item)}"
        )
    return tuple(_checked_int(kind, f"channel[{index}]", value, width) for index, value in enumerate(item))


@dataclass(frozen=True)
class Uop:
    """One issue0 uop payload (the implicitly accepted transaction)."""

    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    fuType: int = 0
    opcode: int = 0
    chanelIdx: int = 0
    uopIdx: int = 0
    gpRen_0: int = 0
    fpRen_0: int = 0
    vpRen_0: int = 0
    psrc_0: int = 0
    bypassDelay_0: int = 0
    bypassSource_0_idx: int = 0
    gpWen: int = 0
    fpWen: int = 0
    vpWen: int = 0
    pdest: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    latency: int = 0
    sqIdx_first_flag: int = 0
    sqIdx_second_flag: int = 0
    sqIdx_value: int = 0
    src12Rev: int = 0

    def __post_init__(self) -> None:
        for name, width in UOP_FIELD_WIDTHS.items():
            _checked_int("Uop", name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object], *, require_all: bool = False, **overrides) -> "Uop":
        """Strict constructor: reject unknown keys, optionally require every field."""

        unknown = sorted(set(mapping) - set(UOP_FIELD_WIDTHS))
        if unknown:
            raise UnknownFieldError(f"Uop has no field(s) {unknown}")
        if require_all:
            missing = sorted(set(UOP_FIELD_WIDTHS) - set(mapping))
            if missing:
                raise MissingFieldError(f"Uop is missing required field(s) {missing}")
        data = dict(mapping)
        data.update(overrides)
        return cls(**data)

    @property
    def uid(self) -> tuple[int, int, int]:
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer)

    @property
    def fu_sel(self) -> int:
        return (self.fuType >> 17) & 1

    @property
    def wakeup_excluded(self) -> bool:
        return bool((self.fuType >> 23) & 1) or bool((self.fuType >> 25) & 1)

    @property
    def wakeup_stage(self) -> int | None:
        """The pipe stage (0 or 1) that may report a wakeup, or ``None``."""

        if not self.vpWen or self.wakeup_excluded:
            return None
        if self.latency == 0:
            return 0
        if self.latency == 1:
            return 1
        return None

    @property
    def writeback_eligible(self) -> bool:
        return bool(self.fu_sel) and self.latency == 0

    def issue0_values(self, valid: int) -> dict[str, int]:
        return {
            "valid": 1 if valid else 0,
            "fuType": self.fuType,
            "opcode": self.opcode,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "chanelIdx": self.chanelIdx,
            "uopIdx": self.uopIdx,
            "gpRen_0": self.gpRen_0,
            "fpRen_0": self.fpRen_0,
            "vpRen_0": self.vpRen_0,
            "psrc_0": self.psrc_0,
            "bypassDelay_0": self.bypassDelay_0,
            "bypassSource_0_idx": self.bypassSource_0_idx,
            "gpWen": self.gpWen,
            "fpWen": self.fpWen,
            "vpWen": self.vpWen,
            "pdest": self.pdest,
            "v0Wen": self.v0Wen,
            "vlWen": self.vlWen,
            "latency": self.latency,
            "sqIdx_first_flag": self.sqIdx_first_flag,
            "sqIdx_second_flag": self.sqIdx_second_flag,
            "sqIdx_value": self.sqIdx_value,
            "src12Rev": self.src12Rev,
        }


def minimal_legal_uop(robIdx_value: int = 0x10, *_, **overrides) -> Uop:
    """Return the smallest legal no-flush, no-failure issue request.

    Only the identity and a neutral payload are required; callers override the
    fields that carry the behaviour under test.  The returned object still runs
    the full width/domain checks of :class:`Uop`.
    """

    values = {"robIdx_value": robIdx_value}
    values.update(overrides)
    return Uop.from_mapping(values)


# ---------------------------------------------------------------------------
# Independent, RTL-free oracle helpers for the basic transaction API.
# These read only the input history/Uop, never the DUT output or RTL body.
# ---------------------------------------------------------------------------
def expected_ex0_control(uop: Uop) -> dict[str, int]:
    """Expected ex0 control/bypass passthrough for one accepted request."""

    return {
        "ctrl_robIdx_flag": uop.robIdx_flag,
        "ctrl_robIdx_value": uop.robIdx_value,
        "ctrl_robIdx_isFormer": uop.robIdx_isFormer,
        "ctrl_uopIdx": uop.uopIdx,
        "ctrl_fuType": uop.fuType,
        "ctrl_opcode": uop.opcode,
        "ctrl_latency": uop.latency,
        "ctrl_pdest": uop.pdest,
        "ctrl_sqIdx_first_flag": uop.sqIdx_first_flag,
        "ctrl_sqIdx_second_flag": uop.sqIdx_second_flag,
        "ctrl_sqIdx_value": uop.sqIdx_value,
        "ctrl_src12Rev": uop.src12Rev,
        "bypassCtrl_gpRen_0": uop.gpRen_0,
        "bypassCtrl_fpRen_0": uop.fpRen_0,
        "bypassCtrl_vpRen_0": uop.vpRen_0,
        "bypassCtrl_bypassSource_0_idx": uop.bypassSource_0_idx,
        "bypassCtrl_bypassDelay_0": uop.bypassDelay_0,
    }


def expected_read_port(uop: Uop) -> dict[str, int]:
    """Expected is1 vector-read address/metadata for one emitted request."""

    return {
        "ren": uop.vpRen_0,
        "addr": uop.psrc_0 & 0x7F,
        "robIdx_flag": uop.robIdx_flag,
        "robIdx_value": uop.robIdx_value,
        "robIdx_isFormer": uop.robIdx_isFormer,
        "chanelIdx": uop.chanelIdx,
    }


def expected_wakeup(uop: Uop) -> dict[str, int]:
    """Expected wakeup fields; only zero-delay and low pdest bits are in scope."""

    wen = 1 if uop.wakeup_stage is not None else 0
    return {"wen": wen, "pdest": uop.pdest & 0x7F, "delay": 0}


def expected_writeback(uop: Uop) -> dict[str, int]:
    """Expected VSTD ROB/SQ writeback validity and constant sqWb fuType."""

    valid = 1 if uop.writeback_eligible else 0
    return {"rob_valid": valid, "sq_valid": valid, "sq_fuType": 0x00020000}


@dataclass(frozen=True)
class FlushSpec:
    """The redirect flush triple actually consumed by this issue pipe."""

    valid: int = 0
    level: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0

    def __post_init__(self) -> None:
        for name, width in FLUSH_FIELD_WIDTHS.items():
            _checked_int("FlushSpec", name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object], *, require_all: bool = False) -> "FlushSpec":
        unknown = sorted(set(mapping) - set(FLUSH_FIELD_WIDTHS))
        if unknown:
            raise UnknownFieldError(f"FlushSpec has no field(s) {unknown}")
        if require_all:
            missing = sorted(set(FLUSH_FIELD_WIDTHS) - set(mapping))
            if missing:
                raise MissingFieldError(f"FlushSpec is missing required field(s) {missing}")
        return cls(**dict(mapping))

    def values(self) -> dict[str, int]:
        # The 25 non-robIdx payloads are confirmed no-fanout for this layer
        # (OP-13); neutral zeros model the producer, they are not a fill-in of
        # a missing field the DUT consumes.
        return {
            "valid": self.valid,
            "ftqIdx_flag": 0,
            "ftqIdx_value": 0,
            "canTrain": 0,
            "pc": 0,
            "taken": 0,
            "ftqOffset": 0,
            "isRVC": 0,
            "attribute_branchType": 0,
            "attribute_rasAction": 0,
            "target": 0,
            "level": self.level,
            "backendIGPF": 0,
            "backendIPF": 0,
            "backendIAF": 0,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "interrupt": 0,
            "isMisPred": 0,
            "isFromLoad": 0,
            "fullTarget": 0,
            "satpFlush": 0,
            "stFtqIdx_flag": 0,
            "stFtqIdx_value": 0,
            "stFtqOffset": 0,
            "stIsRVC": 0,
            "debugIsCtrl": 0,
            "debugIsMemVio": 0,
        }


@dataclass(frozen=True)
class Is0Ctrl:
    """The is0 control inputs (read-fail, write-fail, load-cancel)."""

    rd_fail: int = 0
    wt_fail: int = 0
    ld_cancel: int = 0

    def __post_init__(self) -> None:
        for name, width in IS0_CTRL_FIELD_WIDTHS.items():
            _checked_int("Is0Ctrl", name, getattr(self, name), width)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object], *, require_all: bool = False) -> "Is0Ctrl":
        unknown = sorted(set(mapping) - set(IS0_CTRL_FIELD_WIDTHS))
        if unknown:
            raise UnknownFieldError(f"Is0Ctrl has no field(s) {unknown}")
        if require_all:
            missing = sorted(set(IS0_CTRL_FIELD_WIDTHS) - set(mapping))
            if missing:
                raise MissingFieldError(f"Is0Ctrl is missing required field(s) {missing}")
        return cls(**dict(mapping))

    def values(self) -> dict[str, int]:
        return {"rdFail": self.rd_fail, "wtFail": self.wt_fail, "ldCancel": self.ld_cancel}


@dataclass(frozen=True)
class WritebackBus:
    """Vector writeback bus values used by the bypass network."""

    vpM1: tuple[int, ...] = (0,) * WRITEBACK_CHANNELS
    vpW0: tuple[int, ...] = (0,) * WRITEBACK_CHANNELS
    vpW1: tuple[int, ...] = (0,) * WRITEBACK_CHANNELS

    def __post_init__(self) -> None:
        for group in WRITEBACK_GROUPS:
            object.__setattr__(self, group, _checked_tuple_widths(f"WritebackBus.{group}", getattr(self, group), VECTOR_WIDTH))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object], *, require_all: bool = False) -> "WritebackBus":
        unknown = sorted(set(mapping) - set(WRITEBACK_GROUPS))
        if unknown:
            raise UnknownFieldError(f"WritebackBus has no group(s) {unknown}")
        if require_all:
            missing = sorted(set(WRITEBACK_GROUPS) - set(mapping))
            if missing:
                raise MissingFieldError(f"WritebackBus is missing required group(s) {missing}")
        return cls(**dict(mapping))

    def values(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for group, values in (("vpWbM1", self.vpM1), ("vpWb0", self.vpW0), ("vpWb1", self.vpW1)):
            for index, value in enumerate(values):
                result[f"{group}_{index}"] = value
        return result


def _zero_gp():
    return {f"gpWb0_{index}": 0 for index in range(9)}


def _zero_fp():
    return {f"fpWb0_{index}": 0 for index in range(7)}


@dataclass(frozen=True)
class InputFrame:
    """Full input value of one or more cycles."""

    uop: Uop | None = None
    flush: FlushSpec = field(default_factory=FlushSpec)
    is0_ctrl: Is0Ctrl = field(default_factory=Is0Ctrl)
    vp_rd_data: int = 0
    writeback: WritebackBus = field(default_factory=WritebackBus)

    def __post_init__(self) -> None:
        if self.uop is not None and not isinstance(self.uop, Uop):
            raise TransactionContractError(f"InputFrame.uop must be Uop or None, got {type(self.uop).__name__}")
        if not isinstance(self.flush, FlushSpec):
            raise TransactionContractError(f"InputFrame.flush must be FlushSpec, got {type(self.flush).__name__}")
        if not isinstance(self.is0_ctrl, Is0Ctrl):
            raise TransactionContractError(f"InputFrame.is0_ctrl must be Is0Ctrl, got {type(self.is0_ctrl).__name__}")
        if not isinstance(self.writeback, WritebackBus):
            raise TransactionContractError(
                f"InputFrame.writeback must be WritebackBus, got {type(self.writeback).__name__}"
            )
        _checked_int("InputFrame", "vp_rd_data", self.vp_rd_data, VECTOR_WIDTH)

    @property
    def valid(self) -> int:
        return 1 if self.uop is not None else 0

    def channel_values(self) -> dict[str, dict[str, int]]:
        uop = self.uop if self.uop is not None else Uop()
        return {
            "flush": self.flush.values(),
            "issue0": uop.issue0_values(self.valid),
            "is0_ctrl": self.is0_ctrl.values(),
            "vp_rd_data": {"data": self.vp_rd_data},
            "vp_wb": self.writeback.values(),
            "gp_wb": _zero_gp(),
            "fp_wb": _zero_fp(),
        }

    def with_uop(self, uop: Uop | None) -> "InputFrame":
        return replace(self, uop=uop)

    def with_context(self, **changes) -> "InputFrame":
        return replace(self, **changes)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, object], *, require_all: bool = False) -> "InputFrame":
        """Strict frame constructor: unknown keys fail, required keys are checked."""

        names = ("uop", "flush", "is0_ctrl", "vp_rd_data", "writeback")
        unknown = sorted(set(mapping) - set(names))
        if unknown:
            raise UnknownFieldError(f"InputFrame has no field(s) {unknown}")
        if require_all:
            missing = sorted(set(names) - set(mapping))
            if missing:
                raise MissingFieldError(f"InputFrame is missing required field(s) {missing}")
        return cls(**dict(mapping))


IDLE_FRAME = InputFrame()


@dataclass(frozen=True)
class OutputSnapshot:
    """Frozen copy of every output channel sampled on one rising edge."""

    raw: Mapping[str, Mapping[str, int]]

    def channel(self, name: str) -> Mapping[str, int]:
        return self.raw[name]

    def value(self, channel: str, field: str) -> int:
        return int(self.raw[channel][field])

    @property
    def ex0_valid(self) -> int:
        return self.value("ex0", "valid")

    @property
    def ex0_uid(self) -> tuple[int, int, int]:
        return (
            self.value("ex0", "ctrl_robIdx_flag"),
            self.value("ex0", "ctrl_robIdx_value"),
            self.value("ex0", "ctrl_robIdx_isFormer"),
        )

    @property
    def ex0(self) -> Mapping[str, int]:
        return self.channel("ex0")

    @property
    def rob_wb(self) -> Mapping[str, int]:
        return self.channel("rob_wb")

    @property
    def sq_wb(self) -> Mapping[str, int]:
        return self.channel("sq_wb")

    @property
    def is1_vp_rd(self) -> Mapping[str, int]:
        return self.channel("is1_vp_rd")

    @property
    def vp_wakeup(self) -> Mapping[str, int]:
        return self.channel("vp_wakeup")

    @property
    def is0_resp(self) -> Mapping[str, int]:
        return self.channel("is0_resp")

    @property
    def is1_resp(self) -> Mapping[str, int]:
        return self.channel("is1_resp")


def snapshot_from_bundles(bundle_values: Mapping[str, object]) -> OutputSnapshot:
    """Build an immutable snapshot from ``Bundle.sample()`` values."""

    raw = {name: dict(value.as_dict()) for name, value in bundle_values.items()}
    return OutputSnapshot(MappingProxyType({name: MappingProxyType(fields) for name, fields in raw.items()}))


@dataclass(frozen=True)
class CompletionEvent:
    """One ex0 *response* for an earlier accepted request (a completion duty)."""

    seq: int
    uid: tuple[int, int, int]
    uop: Uop
    accept_cycle: int
    complete_cycle: int
    snapshot: OutputSnapshot
    writeback: bool

    @property
    def ex0(self) -> Mapping[str, int]:
        return self.snapshot.ex0


@dataclass
class TransactionHandle:
    """A request that has been *emitted* and *implicitly accepted*.

    ``state`` is ``accepted`` until the matching :class:`CompletionEvent`
    arrives, then ``completed``.  A handle left ``accepted`` at the end of a
    test is an explicit unfinished obligation, never a silent pass.
    """

    seq: int
    uop: Uop
    accept_cycle: int
    state: str = "accepted"
    completion_cycle: int | None = None
    completion: CompletionEvent | None = None

    @property
    def accepted(self) -> bool:
        return self.state in ("accepted", "completed")

    @property
    def completed(self) -> bool:
        return self.state == "completed"

    @property
    def outstanding(self) -> bool:
        return self.state == "accepted"


# ---------------------------------------------------------------------------
# Method -> scenario -> checkpoint traceability for the basic transaction API.
# Labels only declare the association; they neither create verification credit
# nor replace the independent comparison performed by the checker.
# ---------------------------------------------------------------------------
API_TRACEABILITY = MappingProxyType({
    "offer": {
        "description": "emit one issue0 request; acceptance is implicit on the next rising edge",
        "scenarios": ("S-INGRESS-SINGLE", "S-PIPE-BACK2BACK", "S-PIPE-BUBBLE", "S-IDLE-BUBBLE"),
        "checkpoints": ("CK-INGRESS", "CK-PIPE-ADV", "CK-COVER-IDLE"),
        "coverage_groups": ("COV-INGRESS", "COV-IDLE"),
    },
    "receive": {
        "description": "return the bounded ex0 response for the oldest outstanding request",
        "scenarios": ("S-EX0-PAYLOAD", "S-VSTDWB-VALID", "S-VSTDWB-INVALID"),
        "checkpoints": ("CK-EX0-OUT", "CK-VSTDWB"),
        "coverage_groups": ("COV-EX0", "COV-VSTDWB"),
    },
    "settle": {
        "description": "drain every accepted request, then enforce the completion obligation",
        "scenarios": ("S-PIPE-BUBBLE", "S-IDLE-BUBBLE"),
        "checkpoints": ("CK-PIPE-ADV", "CK-COVER-IDLE"),
        "coverage_groups": ("COV-INGRESS", "COV-IDLE"),
    },
    "expected_read_port": {
        "description": "independent ren/addr/metadata oracle for future vp-read API tests",
        "scenarios": ("S-VPREAD-ADDR-ON", "S-VPREAD-ADDR-OFF"),
        "checkpoints": ("CK-VPREAD",),
        "coverage_groups": ("COV-VPREAD",),
    },
    "expected_wakeup": {
        "description": "independent wen/pdest/delay oracle for future wakeup API tests",
        "scenarios": ("S-WAKEUP-LAT0", "S-WAKEUP-LAT1", "S-WAKEUP-EXCLUDE", "S-WAKEUP-OR"),
        "checkpoints": ("CK-WAKEUP",),
        "coverage_groups": ("COV-WAKEUP",),
    },
    "expected_writeback": {
        "description": "independent writeback-validity oracle for future VSTD API tests",
        "scenarios": ("S-VSTDWB-VALID", "S-VSTDWB-INVALID"),
        "checkpoints": ("CK-VSTDWB",),
        "coverage_groups": ("COV-VSTDWB",),
    },
})
