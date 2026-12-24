"""Stable transaction API for the IssueQueueFaluFmul environment.

This module is deliberately pure Python: it holds no Toffee or native-DUT
imports, so the legal-domain checks can be exercised without a simulator.  The
environment (``env/__init__.py``) translates these transaction objects into the
real pin overlays and owns all clock advancement; tests must go through the
environment and never touch physical pins.

Four transaction phases are kept distinct, because "the driver was called",
"the DUT accepted the offer", "the execution unit completed the item" and "the
run is settled" are different facts (see ``guide_doc/ut_environment.md``):

* **request / offer** -- :class:`EnqRequest`, :class:`FlushRequest`,
  :class:`Response`, :class:`BusyTableRead`, :class:`WakeupEvent`.  These are
  *proposed* stimuli with a validated legal domain.  Building one says nothing
  about whether the DUT accepted or acted on it.
* **accept** -- :class:`EnqAccept` / :class:`EnqOffer`.  ``EnqOffer.accepted``
  is the *contract-level* accepted set at the offer edge: an enqueue request is
  accepted by the contract when ``valid=1`` and ``~in_flush_valid`` (P-ENQ).
  The observed occupancy must still be compared separately; the offer result is
  never evidence that the DUT actually stored the item.
* **response / completion** -- :class:`Response`.  An execution-unit
  success/fail/cancel for one ``resp`` channel.  A success frees a matching
  in-flight item (P-RESP); matching timing itself is a residual
  (SC-RESP-MATCH-TIMING), so this object does not claim a match.
* **finish / teardown** -- :class:`FinishReport`.  Caller-side obligation
  accounting (accepted / completed / flushed / outstanding).  It is computed
  from the independent input history only; ``env.finish`` never fabricates a
  response, issue or reset to "clear" debt.

Independent criterion for the later basic-API tests
----------------------------------------------------
``ut_reference_model=false`` does not remove the independent expected result.
For the minimal legal transaction the criterion is a fixed property from the
accepted spec, not a read of the DUT:

* after asynchronous reset and release, the status is
  ``{valid_num: 0, can_accept: 1, busytable_valid: 0}`` (R-RESET);
* after ``k`` contract-accepted enqueues with no matching success response and
  no flush, the expected effective count is ``k`` (R-ENQ-ACCEPT + R-STATUS:
  ``validNum`` equals the number of valid items); and
* ``expected_valid_num(accepted, completed, flushed)`` gives the same invariant
  for longer histories.

The minimal legal transaction is therefore a single :meth:`EnqRequest.minimal`
offer at port 0 with flush released: width-legal payload, no external response,
expected effective count 1 after the accept edge and seen at the next edge.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

# ---------------------------------------------------------------------------
# Legal domains taken from the real exported pins (see env.INPUT_SCHEMA)
# ---------------------------------------------------------------------------

ENQ_FIELD_WIDTHS: dict[str, int] = {
    "fuType": 32,
    "opcode": 12,
    "src12Rev": 1,
    "uopIdx": 3,
    "lastUop": 1,
    "fpWen": 1,
    "frm": 3,
    "fflagsWen": 1,
    "latency": 3,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "pdest": 8,
}

# name -> (length, element width)
ENQ_VECTOR_WIDTHS: dict[str, tuple[int, int]] = {
    "srcType": (3, 4),
    "psrc": (3, 8),
    "srcState": (3, 1),
}

# fixed 3x3 matrix of 2-bit entries
SRC_LOAD_DEPENDENCY_WIDTH = 2

ENQ_FIELDS: frozenset[str] = frozenset(
    (*ENQ_FIELD_WIDTHS, *ENQ_VECTOR_WIDTHS, "srcLoadDependency")
)

FLUSH_FIELD_WIDTHS: dict[str, int] = {
    "level": 1,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
}

RESP_CHANNELS: tuple[str, ...] = ("is0", "is1", "ex0", "ex1")
RESP_CANCEL_WIDTH = 1
RESP_CANCEL_COUNT = 3

BUSY_TABLE_WIDTH = 12

WAKEUP_KINDS: tuple[str, ...] = ("m4", "m2", "m2d1")
WAKEUP_GROUPS = 7
WAKEUP_PDEST_WIDTH = 8
WAKEUP_LOAD_DEP_WIDTH = 2
WAKEUP_LOAD_DEP_COUNT = 3

# Fixed post-reset independent expectation (R-RESET).
RESET_STATUS: dict[str, int] = {
    "valid_num": 0,
    "can_accept": 1,
    "busytable_valid": 0,
}


class TransactionError(ValueError):
    """Raised when a transaction is outside its legal domain or malformed."""


def _check_int(name: str, value: Any, width: int) -> int:
    """Return ``value`` as an int, rejecting non-ints and out-of-width values."""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(
            f"{name}: expected an int in [0, {(1 << width) - 1}], "
            f"got {value!r} ({type(value).__name__})"
        )
    high = (1 << width) - 1
    if not 0 <= value <= high:
        raise TransactionError(
            f"{name}: value {value} outside legal {width}-bit range [0, {high}]"
        )
    return value


def _check_vector(name: str, value: Any, length: int, width: int) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)):
        raise TransactionError(f"{name}: expected a sequence of {length} ints")
    if len(value) != length:
        raise TransactionError(
            f"{name}: expected {length} entries, got {len(value)}"
        )
    return tuple(
        _check_int(f"{name}[{index}]", item, width)
        for index, item in enumerate(value)
    )


def _check_matrix(
    name: str, value: Any, rows: int, cols: int, width: int
) -> tuple[tuple[int, ...], ...]:
    if not isinstance(value, (list, tuple)):
        raise TransactionError(f"{name}: expected a {rows}x{cols} matrix")
    if len(value) != rows:
        raise TransactionError(f"{name}: expected {rows} rows, got {len(value)}")
    return tuple(
        _check_vector(f"{name}[{row}]", row_value, cols, width)
        for row, row_value in enumerate(value)
    )


# ---------------------------------------------------------------------------
# Request / offer phase
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EnqRequest:
    """One dispatch enqueue offer, width-validated against the real port.

    The fields mirror ``in_enq_<index>_bits_*`` one-to-one.  ``valid`` is not a
    field here: offering a request means ``valid=1``; an absent port simply has
    no :class:`EnqRequest` at that index.  ``robIdx_*`` together with the other
    payload fields are the item identity used later for response/flush compare.
    """

    fuType: int
    opcode: int
    src12Rev: int
    srcType: tuple[int, int, int]
    uopIdx: int
    lastUop: int
    fpWen: int
    frm: int
    fflagsWen: int
    latency: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    chanelIdx: int
    psrc: tuple[int, int, int]
    pdest: int
    srcState: tuple[int, int, int]
    srcLoadDependency: tuple[
        tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]
    ]

    def __post_init__(self) -> None:
        for name, width in ENQ_FIELD_WIDTHS.items():
            _check_int(name, getattr(self, name), width)
        for name, (length, width) in ENQ_VECTOR_WIDTHS.items():
            normalized = _check_vector(name, getattr(self, name), length, width)
            object.__setattr__(self, name, normalized)
        matrix = _check_matrix(
            "srcLoadDependency",
            self.srcLoadDependency,
            3,
            3,
            SRC_LOAD_DEPENDENCY_WIDTH,
        )
        object.__setattr__(self, "srcLoadDependency", matrix)

    @classmethod
    def build(cls, **fields: Any) -> "EnqRequest":
        """Construct from keyword fields, rejecting unknown or missing keys."""

        provided = set(fields)
        missing = sorted(ENQ_FIELDS - provided)
        unknown = sorted(provided - ENQ_FIELDS)
        if missing:
            raise TransactionError(f"missing enqueue fields: {missing}")
        if unknown:
            raise TransactionError(f"unknown enqueue fields: {unknown}")
        return cls(**fields)

    @classmethod
    def minimal(
        cls,
        *,
        fuType: int = 0,
        opcode: int = 0,
        latency: int = 0,
        robIdx_flag: int = 0,
        robIdx_value: int = 0,
        robIdx_isFormer: int = 0,
        chanelIdx: int = 0,
        uopIdx: int = 0,
        psrc: Sequence[int] = (0, 0, 0),
        pdest: int = 0,
        srcState: Sequence[int] = (0, 0, 0),
        fpWen: int = 0,
    ) -> "EnqRequest":
        """Build the minimal width-legal enqueue offer.

        Auxiliary fields default to their legal all-zero value; the identity
        fields (``robIdx_*``, ``psrc``/``pdest``, ``fuType``/``opcode``) can be
        overridden so scenarios can tell items apart.  Payload semantics such as
        opcode numbering are upstream; this layer only guarantees the encoding
        fits the exported width.
        """

        return cls(
            fuType=fuType,
            opcode=opcode,
            src12Rev=0,
            srcType=(0, 0, 0),
            uopIdx=uopIdx,
            lastUop=0,
            fpWen=fpWen,
            frm=0,
            fflagsWen=0,
            latency=latency,
            robIdx_flag=robIdx_flag,
            robIdx_value=robIdx_value,
            robIdx_isFormer=robIdx_isFormer,
            chanelIdx=chanelIdx,
            psrc=tuple(psrc),
            pdest=pdest,
            srcState=tuple(srcState),
            srcLoadDependency=((0, 0, 0), (0, 0, 0), (0, 0, 0)),
        )

    @property
    def identity(self) -> tuple[int, int, int, int]:
        """Stable identity used to match later issue/response/flush history."""

        return (
            self.robIdx_flag,
            self.robIdx_value,
            self.robIdx_isFormer,
            self.chanelIdx,
        )

    def to_port_fields(self) -> dict[str, Any]:
        """Return the ``enq[index]`` bit overlay, excluding ``valid``."""

        return {
            "fuType": self.fuType,
            "opcode": self.opcode,
            "src12Rev": self.src12Rev,
            "srcType": list(self.srcType),
            "uopIdx": self.uopIdx,
            "lastUop": self.lastUop,
            "fpWen": self.fpWen,
            "frm": self.frm,
            "fflagsWen": self.fflagsWen,
            "latency": self.latency,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
            "chanelIdx": self.chanelIdx,
            "psrc": list(self.psrc),
            "pdest": self.pdest,
            "srcState": list(self.srcState),
            "srcLoadDependency": [list(row) for row in self.srcLoadDependency],
        }


@dataclass(frozen=True)
class FlushRequest:
    """One commit/redirect flush request (``in_flush_*``)."""

    level: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int

    def __post_init__(self) -> None:
        for name, width in FLUSH_FIELD_WIDTHS.items():
            _check_int(name, getattr(self, name), width)

    def to_port_fields(self, *, valid: int = 1) -> dict[str, Any]:
        return {
            "valid": _check_int("flush.valid", valid, 1),
            "level": self.level,
            "robIdx_flag": self.robIdx_flag,
            "robIdx_value": self.robIdx_value,
            "robIdx_isFormer": self.robIdx_isFormer,
        }


@dataclass(frozen=True)
class Response:
    """One execution-unit response on a single ``resp`` channel.

    ``success`` and ``fail`` are mutually exclusive; ``srcCancel`` marks
    individual source lanes.  The object only models the legal encoding; whether
    a response matches an in-flight item is the open matching-timing residual
    (SC-RESP-MATCH-TIMING).
    """

    channel: str
    success: int = 0
    fail: int = 0
    srcCancel: tuple[int, int, int] = (0, 0, 0)

    def __post_init__(self) -> None:
        if self.channel not in RESP_CHANNELS:
            raise TransactionError(
                f"response.channel {self.channel!r} not in {RESP_CHANNELS}"
            )
        success = _check_int("response.success", self.success, 1)
        fail = _check_int("response.fail", self.fail, 1)
        if success and fail:
            raise TransactionError(
                "response.success and response.fail are mutually exclusive"
            )
        cancel = _check_vector(
            "response.srcCancel",
            self.srcCancel,
            RESP_CANCEL_COUNT,
            RESP_CANCEL_WIDTH,
        )
        object.__setattr__(self, "srcCancel", cancel)

    def to_port_fields(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "fail": self.fail,
            "srcCancel": list(self.srcCancel),
        }


@dataclass(frozen=True)
class BusyTableRead:
    """One write-back busy-table read value (``in_fromWbFuBusyTable_*``)."""

    value: int

    def __post_init__(self) -> None:
        _check_int("busyTable.value", self.value, BUSY_TABLE_WIDTH)


@dataclass(frozen=True)
class WakeupEvent:
    """One legal wakeup offer from the wakeup network (M4/M2/M2+1)."""

    kind: str
    index: int
    wen: int = 0
    pdest: int = 0
    isLoad: int = 0
    loadDependency: tuple[int, int, int] = (0, 0, 0)

    def __post_init__(self) -> None:
        if self.kind not in WAKEUP_KINDS:
            raise TransactionError(
                f"wakeup.kind {self.kind!r} not in {WAKEUP_KINDS}"
            )
        if not 0 <= self.index < WAKEUP_GROUPS:
            raise TransactionError(
                f"wakeup.index {self.index} outside [0, {WAKEUP_GROUPS - 1}]"
            )
        _check_int("wakeup.wen", self.wen, 1)
        _check_int("wakeup.pdest", self.pdest, WAKEUP_PDEST_WIDTH)
        _check_int("wakeup.isLoad", self.isLoad, 1)
        dependency = _check_vector(
            "wakeup.loadDependency",
            self.loadDependency,
            WAKEUP_LOAD_DEP_COUNT,
            WAKEUP_LOAD_DEP_WIDTH,
        )
        object.__setattr__(self, "loadDependency", dependency)

    def to_wakeup_override(self) -> dict[str, Any]:
        """Return ``{"wakeup": {kind: [7 slots]}}`` with only ``index`` driven."""

        slots: list[dict[str, Any]] = [{} for _ in range(WAKEUP_GROUPS)]
        if self.kind == "m4":
            slots[self.index] = {
                "wen": self.wen,
                "pdest": self.pdest,
                "isLoad": self.isLoad,
            }
        else:
            slots[self.index] = {
                "wen": self.wen,
                "pdest": self.pdest,
                "loadDependency": list(self.loadDependency),
            }
        return {"wakeup": {self.kind: slots}}


# ---------------------------------------------------------------------------
# Accept phase
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EnqAccept:
    """Contract-level acceptance of one offer at its accept edge.

    This is *not* DUT proof: it records that the offer met the documented accept
    condition (``valid & ~flush_valid``).  Observed occupancy must be compared by
    the caller against the independent count.
    """

    index: int
    request: EnqRequest


@dataclass(frozen=True)
class EnqOffer:
    """Result of offering up to two enqueue requests on one edge."""

    offered: tuple[EnqRequest, ...]
    flush: FlushRequest | None = None
    accepted: tuple[EnqAccept, ...] = ()

    @property
    def suppressed(self) -> bool:
        """Whether a same-edge flush suppressed every offer (P-ENQ)."""

        return bool(self.offered) and not self.accepted


def contract_accepts(
    requests: Mapping[int, EnqRequest] | Sequence[EnqRequest | None],
    flush: FlushRequest | None,
) -> EnqOffer:
    """Compute the contract-level accept set for an enqueue offer edge.

    Accept rule (P-ENQ): an enqueue request is accepted when its ``valid`` is
    asserted and ``in_flush_valid`` is low.  A same-edge flush suppresses all
    enqueues on that edge.
    """

    if isinstance(requests, Mapping):
        items = list(requests.items())
    else:
        items = [
            (index, request)
            for index, request in enumerate(requests)
            if request is not None
        ]
    for index, request in items:
        if not isinstance(index, int) or not 0 <= index < 2:
            raise TransactionError(f"enqueue port index {index!r} outside 0..1")
        if not isinstance(request, EnqRequest):
            raise TransactionError(
                f"enqueue request on port {index} is not an EnqRequest: {request!r}"
            )
    offered = tuple(request for _, request in items)
    flush_active = flush is not None and flush.to_port_fields()["valid"] == 1
    accepted = (
        ()
        if flush_active
        else tuple(EnqAccept(index, request) for index, request in items)
    )
    return EnqOffer(offered=offered, flush=flush, accepted=accepted)


# ---------------------------------------------------------------------------
# Finish / teardown accounting
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FinishReport:
    """Caller-side obligation accounting at end of a scenario.

    Derived only from the independent accept/complete/flush history; it never
    reads the DUT and never triggers a response, issue or reset.
    """

    accepted: int
    completed: int = 0
    flushed: int = 0

    def __post_init__(self) -> None:
        for name in ("accepted", "completed", "flushed"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise TransactionError(f"finish.{name}: expected a non-negative int")
        if self.completed + self.flushed > self.accepted:
            raise TransactionError(
                "finish: completed+flushed exceeds accepted "
                f"({self.completed}+{self.flushed}>{self.accepted})"
            )

    @property
    def outstanding(self) -> int:
        return self.accepted - self.completed - self.flushed

    @property
    def settled(self) -> bool:
        return self.outstanding == 0


def expected_valid_num(
    *, accepted: int, completed: int = 0, flushed: int = 0
) -> int:
    """Independent expected effective count (R-STATUS occupancy invariant)."""

    return FinishReport(accepted=accepted, completed=completed, flushed=flushed).outstanding
