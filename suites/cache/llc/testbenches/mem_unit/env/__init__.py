"""mem_unit verification environment.

Responsibilities
----------------
* ``env.bundle`` maps every real ``mem_unit`` pin onto a typed channel bundle
  and validates width, direction, ownership and completeness against the live
  Picker metadata before any stimulus or sampling.
* :class:`MemUnitEnv` drives input channels in the falling-edge drive window,
  captures one immutable snapshot of every output channel per sampled rising
  edge (through a Toffee ``SamplingMonitor`` when attached), and routes
  comparisons through the framework ``ut_check`` scoreboard.
* The root ``env`` fixture (``ut_project/conftest.py``) owns one
  :class:`Execution` over ``XCommClockBackend(dut.GetXClock())`` and releases
  the backend before the native DUT fixture calls ``Finish()``.

Most ``mem_unit`` input channels (alloc, responses, ``respInfo``) have no
ready handshake; the environment therefore uses explicit single-cycle drives
and synchronous multi-channel snapshots instead of ReadyValid drivers.  The
``txreq``/``txdat`` ready inputs are level-driven and sampled at the contract
phase.
"""

from __future__ import annotations

from copy import deepcopy
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Callable, Mapping, Sequence

from .backend import MemUnitClockBackend
from toffee import (
    CombStable,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
)

from .bundle import (
    INPUT_SCHEMAS,
    OUTPUT_SCHEMAS,
    S4_TASK_FIELDS,
    S6_TASK_FIELDS,
    TASK_WIDTHS,
    W_BIT,
    W_BANK,
    W_CHI_OPCODE,
    W_DATA,
    W_DBID,
    W_NODE_ID,
    W_PCRD_TYPE,
    W_REQID,
    W_RESP,
    W_SET,
    W_TAG,
    W_TXNID,
    MemUnitBundles,
    bind_mem_unit,
    expected_port_table,
    output_width_table,
    validate_port_contract,
)

if TYPE_CHECKING:
    from .coverage_observer import CoverageObserver

__all__ = [
    "INPUT_SCHEMAS",
    "OUTPUT_SCHEMAS",
    "MemUnitBundles",
    "MemUnitEnv",
    "OutputSnapshot",
    "MemInfoSlot",
    "Task",
    "TransactionRequest",
    "OfferResult",
    "ResponseResult",
    "ObligationRecord",
    "ResponseTimeoutError",
    "OutstandingObligationError",
    "bind_mem_unit",
    "build_alloc_s4_request",
    "build_alloc_s6_request",
    "build_urgent_read_request",
    "build_sn_rxrsp_request",
    "build_rn_rxdat_request",
    "build_rn_rxrsp_request",
    "expected_port_table",
    "output_width_table",
    "validate_channel_payload",
    "validate_port_contract",
]

# Channels driven through the falling-edge single-cycle pulse helper.
PULSE_INPUT_CHANNELS: tuple[str, ...] = (
    "alloc_s4",
    "alloc_s6",
    "urgent_read_req",
    "sn_rxrsp",
    "rn_rxdat",
    "rn_rxrsp",
)

# Level-driven input channels.
LEVEL_INPUT_CHANNELS: tuple[str, ...] = (
    "txreq_ready",
    "txdat_ready",
    "resp_info",
)


def _checked(value: Any, width: int, name: str) -> int:
    """Validate an unsigned field value against its declared width."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name}: expected int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}: {value:#x} out of range for width {width}")
    return value


def _zero_template(schema: Mapping[str, Any]) -> dict[str, Any]:
    """Return a nested zero payload with the exact schema shape."""
    out: dict[str, Any] = {}
    for key, value in schema.items():
        out[key] = _zero_template(value) if isinstance(value, Mapping) else 0
    return out


def _merge_payload(
    schema: Mapping[str, Any],
    overrides: Mapping[str, Any],
    *,
    path: str,
    require_complete: bool = True,
) -> dict[str, Any]:
    """Merge explicit overrides onto a schema, rejecting unknown/missing fields.

    Missing fields raise by default so a partially wired transaction cannot be
    silently driven as zero.  ``require_complete=False`` is used only when the
    caller intentionally supplies a subset with documented zero defaults.
    """
    unknown = sorted(set(overrides) - set(schema))
    if unknown:
        raise ValueError(f"{path}: unknown fields {unknown}")
    out: dict[str, Any] = {}
    for key, leaf in schema.items():
        if isinstance(leaf, Mapping):
            sub = overrides.get(key)
            if sub is None:
                if require_complete:
                    raise ValueError(f"{path}: missing field {key}")
                sub = {}
            if not isinstance(sub, Mapping):
                raise ValueError(f"{path}.{key}: expected mapping")
            out[key] = _merge_payload(
                leaf, sub, path=f"{path}.{key}", require_complete=require_complete
            )
        else:
            if key not in overrides:
                if require_complete:
                    raise ValueError(f"{path}: missing field {key}")
                out[key] = 0
            else:
                out[key] = _checked(overrides[key], leaf.width, f"{path}.{key}")
    return out


def validate_channel_payload(channel: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a complete channel payload before it can reach the DUT.

    Rejects an unknown channel, unknown fields, missing fields and any value
    outside the derived port width (booleans are rejected as ambiguous with
    ints).  Returns a fresh, fully populated payload and never fills a missing
    field with zero.
    """
    if channel not in PULSE_INPUT_CHANNELS and channel not in LEVEL_INPUT_CHANNELS:
        raise ValueError(
            f"{channel!r}: unknown transaction channel; "
            f"expected one of {PULSE_INPUT_CHANNELS + LEVEL_INPUT_CHANNELS}"
        )
    if not isinstance(payload, Mapping):
        raise ValueError(f"{channel}: payload must be a mapping")
    return _merge_payload(
        INPUT_SCHEMAS[channel], payload, path=channel, require_complete=True
    )


def _as_int_tree(value: Any) -> Any:
    """Convert a sampled BundleValue tree to plain integers (strict on X/Z)."""
    if hasattr(value, "as_dict") and callable(value.as_dict):
        return _as_int_tree(value.as_dict())
    if hasattr(value, "as_int") and callable(value.as_int):
        return value.as_int()
    if isinstance(value, Mapping):
        return {str(key): _as_int_tree(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_as_int_tree(item) for item in value]
    return value


def _collect_widths(value: Any, prefix: str = "") -> dict[str, int]:
    """Return the readable width of every leaf in a sampled BundleValue."""
    if hasattr(value, "width") and hasattr(value, "as_int"):
        return {prefix: int(value.width)}
    if hasattr(value, "keys") and hasattr(value, "__getitem__"):
        out: dict[str, int] = {}
        for key in value.keys():
            key_path = f"{prefix}.{key}" if prefix else str(key)
            out.update(_collect_widths(value[key], key_path))
        return out
    if isinstance(value, Mapping):
        out = {}
        for key, item in value.items():
            key_path = f"{prefix}.{key}" if prefix else str(key)
            out.update(_collect_widths(item, key_path))
        return out
    return {}


@dataclass(frozen=True)
class Task:
    """Common mem_unit task fields carried on alloc_s4 / alloc_s6.

    The five core fields (``set``/``tag``/``reqID``/``txnID``/``chiOpcode``)
    are required; auxiliary CHI attributes default to zero and can be set
    explicitly.  Every field is range-checked against the derived port width.
    """

    set: int
    tag: int
    reqID: int
    txnID: int
    chiOpcode: int
    bank: int = 0
    off: int = 0
    size: int = 0
    refillTask: int = 0
    bufID: int = 0
    replSnp: int = 0
    snpVec_0: int = 0
    tgtID: int = 0
    srcID: int = 0
    homeNID: int = 0
    dbID: int = 0
    fwdNID: int = 0
    fwdTxnID: int = 0
    resp: int = 0
    fwdState: int = 0
    pCrdType: int = 0
    retToSrc: int = 0
    doNotGoToSD: int = 0
    expCompAck: int = 0
    allowRetry: int = 0
    order: int = 0
    memAttr_allocate: int = 0
    memAttr_cacheable: int = 0
    memAttr_device: int = 0
    memAttr_ewa: int = 0
    snpAttr: int = 0

    def __post_init__(self) -> None:
        for name, width in TASK_WIDTHS.items():
            _checked(getattr(self, name), width, f"task.{name}")

    def s4_dict(self) -> dict[str, int]:
        """Return the fields accepted by ``io_fromMainPipe_alloc_s4``."""
        return {name: getattr(self, name) for name in S4_TASK_FIELDS}

    def s6_dict(self) -> dict[str, int]:
        """Return the fields accepted by ``io_fromMainPipe_alloc_s6``."""
        return {name: getattr(self, name) for name in S6_TASK_FIELDS}

    @classmethod
    def from_fields(
        cls, fields: Mapping[str, Any], *, channel: str = "s6"
    ) -> "Task":
        """Build a task from untrusted fields with strict boundary checks.

        Every field of the target alloc channel (``s4`` or ``s6``) must be
        present explicitly; unknown keys, missing keys and out-of-range values
        raise ``ValueError``.  Unlike the convenience constructor, no auxiliary
        field is silently defaulted to zero.
        """
        if not isinstance(fields, Mapping):
            raise ValueError("task fields must be a mapping")
        if channel == "s4":
            allowed = S4_TASK_FIELDS
        elif channel == "s6":
            allowed = S6_TASK_FIELDS
        else:
            raise ValueError(f"task: unknown alloc channel {channel!r}")
        unknown = sorted(set(fields) - set(allowed))
        if unknown:
            raise ValueError(f"task({channel}): unknown fields {unknown}")
        missing = sorted(set(allowed) - set(fields))
        if missing:
            raise ValueError(f"task({channel}): missing fields {missing}")
        values = {
            name: _checked(fields[name], TASK_WIDTHS[name], f"task.{name}")
            for name in allowed
        }
        # Fields outside the channel (e.g. s6-only CHI attributes when building
        # an s4 task) stay at their constructor default; they are not driven by
        # the s4 alloc channel.
        return cls(**values)


@dataclass(frozen=True)
class MemInfoSlot:
    """Decoded fields of one ``io_memInfo_<i>`` observation."""

    valid: int
    set: int
    tag: int
    opcode: int
    reqID: int
    w_datRsp: int

    def as_dict(self) -> dict[str, int]:
        return {
            "valid": self.valid,
            "set": self.set,
            "tag": self.tag,
            "opcode": self.opcode,
            "reqID": self.reqID,
            "w_datRsp": self.w_datRsp,
        }


def _freeze_snapshot(value: Any) -> Any:
    """Detach and recursively freeze one sampled observation tree."""
    if hasattr(value, "as_dict") and callable(value.as_dict):
        return _freeze_snapshot(value.as_dict())
    if hasattr(value, "as_int") and callable(value.as_int):
        return value.as_int()
    if isinstance(value, Mapping) or (
        hasattr(value, "keys") and hasattr(value, "__getitem__")
    ):
        return MappingProxyType(
            {str(key): _freeze_snapshot(value[key]) for key in value.keys()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_snapshot(item) for item in value)
    return value


@dataclass(frozen=True)
class OutputSnapshot:
    """Deeply immutable observation of every output channel at one sampled edge."""

    cycle: int
    mem_info: tuple[MemInfoSlot, ...]
    txreq: Mapping[str, int]
    txdat: Mapping[str, int]
    bypass_data_0: Mapping[str, int]
    bypass_data_1: Mapping[str, int]
    urgent_read_ready: int
    inputs: Mapping[str, Any] = field(repr=False, compare=False, default_factory=dict)
    raw: Mapping[str, Any] = field(repr=False, compare=False, default_factory=dict)
    widths: Mapping[str, int] = field(repr=False, compare=False, default_factory=dict)

    def __post_init__(self) -> None:
        # ``frozen=True`` only blocks attribute replacement.  Freeze every
        # mutable container so a retained per-edge snapshot cannot be rewritten
        # by later stimulus, coverage code, or another consumer.
        for name in (
            "txreq",
            "txdat",
            "bypass_data_0",
            "bypass_data_1",
            "inputs",
            "raw",
            "widths",
        ):
            object.__setattr__(self, name, _freeze_snapshot(getattr(self, name)))

    def mem_info_dicts(self) -> list[dict[str, int]]:
        return [slot.as_dict() for slot in self.mem_info]

    def valid_slots(self) -> list[int]:
        return [i for i, slot in enumerate(self.mem_info) if slot.valid]


class ResponseTimeoutError(TimeoutError):
    """A bounded response wait expired without observing the contract event."""


class OutstandingObligationError(RuntimeError):
    """Accepted transactions remain unresolved at the end-of-test check."""


@dataclass(frozen=True)
class TransactionRequest:
    """A validated request ready to be offered to the DUT.

    Construction is the pure "offer intent" step: it performs no pin access
    and performs the strict value-range, unknown-field and missing-field
    checks.  ``offer()`` later drives it for exactly one sampled edge and
    reports whether the DUT accepted it.
    """

    channel: str
    payload: dict[str, Any]

    def __post_init__(self) -> None:
        validated = validate_channel_payload(self.channel, self.payload)
        object.__setattr__(self, "payload", validated)

    @classmethod
    def from_mapping(
        cls,
        channel: str,
        fields: Mapping[str, Any],
        *,
        require_complete: bool = True,
    ) -> "TransactionRequest":
        """Validate mapping fields at the boundary before building a request."""
        if channel not in PULSE_INPUT_CHANNELS and channel not in LEVEL_INPUT_CHANNELS:
            raise ValueError(f"{channel!r}: unknown transaction channel")
        if not isinstance(fields, Mapping):
            raise ValueError(f"{channel}: payload must be a mapping")
        payload = _merge_payload(
            INPUT_SCHEMAS[channel],
            fields,
            path=channel,
            require_complete=require_complete,
        )
        return cls(channel=channel, payload=payload)


@dataclass(frozen=True)
class OfferResult:
    """Result of offering one validated request for a single sampled edge.

    ``accepted`` distinguishes "the request was taken at this edge" from "the
    request was merely presented": for ``urgent_read_req`` it is the
    ``io_urgentRead_ready`` handshake at the edge; for the ready-less request
    channels (alloc/response) it means the valid pulse was sampled at the edge
    (``acceptance_basis == "sampled-edge"``), while the resulting effect must
    still be checked by the independent expectation on ``snapshot``.
    ``snapshot`` is the immutable post-edge observation with the measured
    widths of every output leaf.
    """

    request: TransactionRequest
    offered_cycle: int
    sampled_cycle: int
    accepted: bool
    acceptance_basis: str
    pre_snapshot: OutputSnapshot
    snapshot: OutputSnapshot

    @property
    def widths(self) -> dict[str, int]:
        """Readable output widths sampled on this edge."""
        return dict(self.snapshot.widths)


@dataclass(frozen=True)
class ResponseResult:
    """First contract response observed by :meth:`MemUnitEnv.receive`.

    The response payload is taken from the falling-edge drive window of the
    cycle whose rising edge completes the handshake (``cycle`` ==
    ``post_snapshot.cycle``).  ``handshake`` is true only when the response
    was actually delivered (``valid && ready`` for txreq/txdat; a one-cycle
    valid pulse for bypass).  ``snapshot.widths`` records the sampled leaf
    widths of that response window.
    """

    kind: str
    payload: dict[str, Any]
    cycle: int
    handshake: bool
    snapshot: OutputSnapshot
    post_snapshot: OutputSnapshot

    @property
    def widths(self) -> dict[str, int]:
        """Readable output widths sampled on the response window."""
        return dict(self.snapshot.widths)


@dataclass
class ObligationRecord:
    """Per-transaction accounting entry for offered/accepted/completed/cancelled.

    ``state`` is one of ``"accepted"`` (outstanding), ``"completed"``,
    ``"cancelled"`` or ``"unaccepted"`` (presented but not taken by the DUT,
    so it never becomes an obligation).  Allocation obligations complete only
    when the corresponding slot is observed to leave ``memInfo.valid``; reset
    cancels outstanding obligations explicitly.
    """

    uid: int
    channel: str
    identity: dict[str, int]
    state: str
    offered_cycle: int
    accepted_cycle: int | None = None
    completed_cycle: int | None = None
    detail: str = ""


def _alloc_request(task: Task, channel: str, extra: Mapping[str, Any]) -> TransactionRequest:
    if not isinstance(task, Task):
        raise TypeError(f"{channel}: task must be a Task, got {type(task).__name__}")
    task_fields = task.s6_dict() if channel == "alloc_s6" else task.s4_dict()
    payload = {"valid": 1, **extra, "task": task_fields}
    return TransactionRequest(channel=channel, payload=payload)


def build_alloc_s6_request(
    task: Task, *, data_0: int, data_1: int
) -> TransactionRequest:
    """Build a validated single-cycle s6 allocation request."""
    return _alloc_request(
        task,
        "alloc_s6",
        {
            "data": {
                "data_0": _checked(data_0, W_DATA, "alloc_s6.data.data_0"),
                "data_1": _checked(data_1, W_DATA, "alloc_s6.data.data_1"),
            }
        },
    )


def build_alloc_s4_request(
    task: Task,
    *,
    s_issueDat: int = 0,
    w_datRsp: int = 0,
    w_dbid: int = 0,
    w_comp: int = 0,
) -> TransactionRequest:
    """Build a validated single-cycle s4 allocation request."""
    return _alloc_request(
        task,
        "alloc_s4",
        {
            "state": {
                "s_issueDat": _checked(s_issueDat, W_BIT, "alloc_s4.state.s_issueDat"),
                "w_datRsp": _checked(w_datRsp, W_BIT, "alloc_s4.state.w_datRsp"),
                "w_dbid": _checked(w_dbid, W_BIT, "alloc_s4.state.w_dbid"),
                "w_comp": _checked(w_comp, W_BIT, "alloc_s4.state.w_comp"),
            }
        },
    )


def build_urgent_read_request(
    *,
    set: int,
    bank: int,
    tag: int,
    tgtID: int,
    srcID: int,
    txnID: int,
    pCrdType: int,
) -> TransactionRequest:
    """Build a validated single-cycle urgentRead request."""
    payload = {
        "valid": 1,
        "set": _checked(set, W_SET, "urgent_read.set"),
        "bank": _checked(bank, W_BANK, "urgent_read.bank"),
        "tag": _checked(tag, W_TAG, "urgent_read.tag"),
        "tgtID": _checked(tgtID, W_NODE_ID, "urgent_read.tgtID"),
        "srcID": _checked(srcID, W_NODE_ID, "urgent_read.srcID"),
        "txnID": _checked(txnID, W_TXNID, "urgent_read.txnID"),
        "pCrdType": _checked(pCrdType, W_PCRD_TYPE, "urgent_read.pCrdType"),
    }
    return TransactionRequest(channel="urgent_read_req", payload=payload)


def build_sn_rxrsp_request(
    *, txnID: int, dbID: int, opcode: int
) -> TransactionRequest:
    """Build a validated single-cycle snRxrsp request."""
    payload = {
        "valid": 1,
        "txnID": _checked(txnID, W_TXNID, "sn_rxrsp.txnID"),
        "dbID": _checked(dbID, W_DBID, "sn_rxrsp.dbID"),
        "opcode": _checked(opcode, W_CHI_OPCODE, "sn_rxrsp.opcode"),
    }
    return TransactionRequest(channel="sn_rxrsp", payload=payload)


def build_rn_rxdat_request(
    *, txnID: int, resp: int, dataID: int, data: int
) -> TransactionRequest:
    """Build a validated single-cycle rnRxdat request."""
    payload = {
        "valid": 1,
        "txnID": _checked(txnID, W_TXNID, "rn_rxdat.txnID"),
        "resp": _checked(resp, W_RESP, "rn_rxdat.resp"),
        "dataID": _checked(dataID, 2, "rn_rxdat.dataID"),
        "data": _checked(data, W_DATA, "rn_rxdat.data"),
    }
    return TransactionRequest(channel="rn_rxdat", payload=payload)


def build_rn_rxrsp_request(*, txnID: int) -> TransactionRequest:
    """Build a validated single-cycle rnRxrsp request."""
    payload = {
        "valid": 1,
        "txnID": _checked(txnID, W_TXNID, "rn_rxrsp.txnID"),
    }
    return TransactionRequest(channel="rn_rxrsp", payload=payload)


class MemUnitEnv:
    """Transaction environment for one ``mem_unit`` instance."""

    def __init__(
        self,
        dut: Any,
        *,
        check: Callable[..., Any] | None = None,
        coverage: bool = False,
        coverage_prefix: str = "mem_unit",
    ) -> None:
        self.dut = dut
        self._check = check
        self.coverage_observer: CoverageObserver | None = None
        if coverage:
            from .coverage_observer import CoverageObserver

            self.coverage_observer = CoverageObserver(
                instance_prefix=coverage_prefix
            )
        self._coverage_reset_active = False
        self.bundles: MemUnitBundles = bind_mem_unit(dut)
        self.clock = dut.clock
        self.reset_pin = self.bundles.control.reset
        self._set_immediate_input_writes()
        self.cycle = 0
        self._capture_seq = 0
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock), capture=self.capture_outputs, capacity=256
        )
        self._execution: Any = None
        self._backend: Any = None
        self._exit_stack: AsyncExitStack | None = None
        self.history: list[OutputSnapshot] = []
        self.offers: list[OfferResult] = []
        self.responses: list[ResponseResult] = []
        self.obligations: list[ObligationRecord] = []
        self._next_uid = 0
        self._last_snapshot: OutputSnapshot | None = None
        self._in_reset = False
        self._drive_state: dict[str, Any] = {
            "alloc_s4": _zero_template(INPUT_SCHEMAS["alloc_s4"]),
            "alloc_s6": _zero_template(INPUT_SCHEMAS["alloc_s6"]),
            "urgent_read_req": _zero_template(INPUT_SCHEMAS["urgent_read_req"]),
            "sn_rxrsp": _zero_template(INPUT_SCHEMAS["sn_rxrsp"]),
            "rn_rxdat": _zero_template(INPUT_SCHEMAS["rn_rxdat"]),
            "rn_rxrsp": _zero_template(INPUT_SCHEMAS["rn_rxrsp"]),
            "txreq_ready": {"ready": 0},
            "txdat_ready": {"ready": 0},
            "resp_info": _zero_template(INPUT_SCHEMAS["resp_info"]),
        }
        self._drive_idle()

    # -- ownership / idle -------------------------------------------------
    def _set_immediate_input_writes(self) -> None:
        """Make driven inputs visible at the very next rising edge.

        Picker's default Rise-mode commits a write after the rising-edge
        evaluation, delaying every input by one cycle.  Immediate writes let
        the DUT sample the value driven in the falling-edge window at the next
        rising edge and let ``reset`` assert asynchronously between edges.
        The clock pin itself is owned by the backend and is never written here.
        """
        for name, (_, direction) in expected_port_table().items():
            if direction == "in" and name != "clock":
                getattr(self.dut, name).AsImmWrite()

    async def __aenter__(self) -> "MemUnitEnv":
        """Start the single Execution and the per-edge SamplingMonitor.

        ``XCommClockBackend`` wraps the DUT's registered ``clock`` pin; the
        ``Execution`` owns the backend's time advancement and the monitor's
        lifecycle.  Only one component path advances time: tests await the
        environment's transaction helpers instead of stepping the DUT directly.
        """
        self.dut.InitClock("clock")
        self._backend = MemUnitClockBackend(self.dut.GetXClock())
        self._exit_stack = AsyncExitStack()
        try:
            self._execution = await self._exit_stack.enter_async_context(
                Execution(self._backend)
            )
            await self._exit_stack.enter_async_context(
                self.monitor.start(self._execution)
            )
        except BaseException as err:
            await self.__aexit__(type(err), err, err.__traceback__)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Release monitor -> Execution -> backend (DUT is released by its owner).

        The exit stack receives the body exception so a cleanup error is
        chained to the first body error instead of replacing it.
        """
        try:
            if self._exit_stack is not None:
                await self._exit_stack.__aexit__(exc_type, exc, tb)
        finally:
            self._exit_stack = None
            self._execution = None
            if self._backend is not None:
                try:
                    self._backend.close()
                finally:
                    self._backend = None

    def _drive_idle(self) -> None:
        for channel in PULSE_INPUT_CHANNELS:
            self._apply_drive(channel, _zero_template(INPUT_SCHEMAS[channel]))
        self._apply_drive("txreq_ready", {"ready": 0})
        self._apply_drive("txdat_ready", {"ready": 0})
        self._apply_drive("resp_info", _zero_template(INPUT_SCHEMAS["resp_info"]))

    def _apply_drive(self, channel: str, payload: Mapping[str, Any]) -> None:
        """Drive exactly one owned input channel and record the input state."""
        if channel in PULSE_INPUT_CHANNELS:
            bundle = self.bundles.inputs[channel]
        elif channel == "txreq_ready":
            bundle = self.bundles.txreq_ready
        elif channel == "txdat_ready":
            bundle = self.bundles.txdat_ready
        elif channel == "resp_info":
            bundle = self.bundles.resp_info
        else:
            raise ValueError(f"{channel}: not an owned input channel")
        bundle.drive(dict(payload))
        self._drive_state[channel] = deepcopy(payload)

    # -- sampling ---------------------------------------------------------
    def sample_outputs(self, *, cycle: int | None = None) -> OutputSnapshot:
        """Sample every output channel at the current phase into a snapshot."""
        raw: dict[str, Any] = {}
        widths: dict[str, int] = {}
        for channel, bundle in self.bundles.outputs.items():
            value = bundle.sample()
            raw[channel] = value
            for leaf_path, width in _collect_widths(value).items():
                widths[f"{channel}.{leaf_path}"] = width
        ints = {channel: _as_int_tree(value) for channel, value in raw.items()}
        mem_info = tuple(
            MemInfoSlot(
                valid=ints["mem_info"][f"m{i}"]["valid"],
                set=ints["mem_info"][f"m{i}"]["set"],
                tag=ints["mem_info"][f"m{i}"]["tag"],
                opcode=ints["mem_info"][f"m{i}"]["opcode"],
                reqID=ints["mem_info"][f"m{i}"]["reqID"],
                w_datRsp=ints["mem_info"][f"m{i}"]["w_datRsp"],
            )
            for i in range(16)
        )
        return OutputSnapshot(
            cycle=self.cycle if cycle is None else cycle,
            mem_info=mem_info,
            txreq=ints["txreq"],
            txdat=ints["txdat"],
            bypass_data_0=ints["bypass_data_0"],
            bypass_data_1=ints["bypass_data_1"],
            urgent_read_ready=ints["urgent_read_rsp"]["ready"],
            inputs=dict(self._drive_state),
            raw=raw,
            widths=widths,
        )

    def capture_outputs(self, event: Any = None) -> OutputSnapshot:
        """Synchronous SamplingMonitor capture hook."""
        self._capture_seq += 1
        return self.sample_outputs(cycle=self._capture_seq)

    def _record(self, snapshot: OutputSnapshot) -> OutputSnapshot:
        self.history.append(snapshot)
        if len(self.history) > 512:
            del self.history[:-512]
        return snapshot

    async def _wait_rise(self) -> OutputSnapshot:
        """Advance to the next rising edge and capture the post-edge snapshot."""
        pre_comb: OutputSnapshot | None = None
        if self.coverage_observer is not None:
            await CombStable()
            pre_comb = self.sample_outputs(cycle=self.cycle)
        await RisingEdge(self.clock)
        if self._execution is not None:
            transfer = await self.monitor.recv()
            snapshot = getattr(transfer, "value", transfer)
        else:
            snapshot = self.sample_outputs(cycle=self.cycle + 1)
        if self.coverage_observer is not None and pre_comb is not None:
            self.coverage_observer.observe_cycle(
                pre_comb=pre_comb,
                post=snapshot,
                inputs=self._drive_state,
                reset_active=self._coverage_reset_active,
            )
        self.cycle = snapshot.cycle
        previous = self._last_snapshot
        self._last_snapshot = snapshot
        if previous is not None and not self._in_reset:
            self._complete_released(previous, snapshot)
        return self._record(snapshot)

    async def sample_drive_window(self) -> OutputSnapshot:
        """Wait for the falling-edge drive window and sample combinational outputs."""
        await FallingEdge(self.clock)
        return self.sample_outputs()

    # -- reset and timing -------------------------------------------------
    async def reset(self, *, cycles: int = 2) -> OutputSnapshot:
        """Assert active-high asynchronous reset, release it, and return idle state.

        Outstanding obligations are cancelled explicitly (a reset is not a
        protocol completion); no response is fabricated for them.
        """
        self._drive_idle()
        self._cancel_outstanding("reset")
        self._in_reset = True
        try:
            if self.coverage_observer is not None:
                self.coverage_observer.on_reset_assert(self._last_snapshot)
            self.reset_pin.Set(1)
            self._coverage_reset_active = True
            for _ in range(cycles):
                await self._wait_rise()
            self.reset_pin.Set(0)
            self._coverage_reset_active = False
            if self.coverage_observer is not None:
                self.coverage_observer.on_reset_release()
            snapshot = await self._wait_rise()
        finally:
            self._in_reset = False
            self._coverage_reset_active = False
        return snapshot

    async def tick(self, *, cycles: int = 1) -> OutputSnapshot:
        """Advance ``cycles`` rising edges, returning the last snapshot."""
        snapshot = None
        for _ in range(cycles):
            snapshot = await self._wait_rise()
        assert snapshot is not None
        return snapshot

    # -- transaction accounting ------------------------------------------
    @property
    def outstanding(self) -> list[ObligationRecord]:
        """Accepted obligations that are neither completed nor cancelled."""
        return [record for record in self.obligations if record.state == "accepted"]

    def _cancel_outstanding(self, reason: str) -> None:
        for record in self.outstanding:
            record.state = "cancelled"
            record.detail = reason

    def _complete_released(
        self, previous: OutputSnapshot, current: OutputSnapshot
    ) -> None:
        """Complete accepted allocations whose slots left ``memInfo.valid``."""
        for index, before in enumerate(previous.mem_info):
            after = current.mem_info[index]
            if not before.valid or after.valid:
                continue
            identity = (before.set, before.tag, before.opcode, before.reqID)
            for record in self.obligations:
                if record.state != "accepted":
                    continue
                if record.channel not in ("alloc_s4", "alloc_s6"):
                    continue
                recorded = (
                    record.identity.get("set"),
                    record.identity.get("tag"),
                    record.identity.get("opcode"),
                    record.identity.get("reqID"),
                )
                if recorded == identity:
                    record.state = "completed"
                    record.completed_cycle = current.cycle
                    record.detail = f"slot {index} released"
                    break

    def _record_obligation(self, result: OfferResult) -> None:
        channel = result.request.channel
        payload = result.request.payload
        if channel == "urgent_read_req":
            state = "completed" if result.accepted else "unaccepted"
            record = ObligationRecord(
                uid=self._next_uid,
                channel=channel,
                identity={"txnID": payload["txnID"]},
                state=state,
                offered_cycle=result.offered_cycle,
                accepted_cycle=result.sampled_cycle if result.accepted else None,
                completed_cycle=None,
                detail=(
                    "urgentRead accepted at sampled edge"
                    if result.accepted
                    else "urgentRead not accepted (ready low)"
                ),
            )
        elif channel in ("sn_rxrsp", "rn_rxdat", "rn_rxrsp"):
            record = ObligationRecord(
                uid=self._next_uid,
                channel=channel,
                identity={"txnID": payload["txnID"]},
                state="completed",
                offered_cycle=result.offered_cycle,
                accepted_cycle=result.sampled_cycle,
                completed_cycle=result.sampled_cycle,
                detail="response delivered to DUT at sampled edge",
            )
        else:
            task = payload["task"]
            identity = {
                "set": task["set"],
                "tag": task["tag"],
                "opcode": task["chiOpcode"],
                "reqID": task["reqID"],
            }
            matched_index: int | None = None
            for index, after in enumerate(result.snapshot.mem_info):
                before = result.pre_snapshot.mem_info[index]
                if before.valid or not after.valid:
                    continue
                if (
                    after.set,
                    after.tag,
                    after.opcode,
                    after.reqID,
                ) == (
                    identity["set"],
                    identity["tag"],
                    identity["opcode"],
                    identity["reqID"],
                ):
                    matched_index = index
                    break
            if matched_index is not None:
                record = ObligationRecord(
                    uid=self._next_uid,
                    channel=channel,
                    identity=identity,
                    state="accepted",
                    offered_cycle=result.offered_cycle,
                    accepted_cycle=result.sampled_cycle,
                    detail=f"slot {matched_index} allocated",
                )
            else:
                record = ObligationRecord(
                    uid=self._next_uid,
                    channel=channel,
                    identity=identity,
                    state="unaccepted",
                    offered_cycle=result.offered_cycle,
                    detail="no new matching memInfo slot (full, bypass or dropped)",
                )
        self._next_uid += 1
        self.obligations.append(record)

    # -- single-cycle offer / send --------------------------------------
    async def offer(
        self, request: TransactionRequest, *, track: bool = True
    ) -> OfferResult:
        """Offer one validated request for exactly one sampled rising edge.

        The request is driven in the falling-edge drive window and released
        right after the rising edge.  This is the "offered -> accepted" step:
        ``OfferResult.accepted`` and ``acceptance_basis`` state what was taken
        at the edge; no DUT response is claimed here.  Use :meth:`receive` to
        wait for a response and :meth:`finish` for the end check.
        """
        if not isinstance(request, TransactionRequest):
            raise TypeError(
                "offer expects a TransactionRequest built via build_*_request"
            )
        channel = request.channel
        if channel not in PULSE_INPUT_CHANNELS:
            raise ValueError(
                f"offer only drives single-cycle request channels, got {channel!r}"
            )
        offered_cycle = self.cycle
        await FallingEdge(self.clock)
        pre_snapshot = self.sample_outputs(cycle=self.cycle)
        self._apply_drive(channel, request.payload)
        snapshot = await self._wait_rise()
        self._apply_drive(channel, _zero_template(INPUT_SCHEMAS[channel]))
        if channel == "urgent_read_req":
            accepted = bool(snapshot.urgent_read_ready)
            basis = "urgent-read-ready"
        else:
            accepted = True
            basis = "sampled-edge"
        result = OfferResult(
            request=request,
            offered_cycle=offered_cycle,
            sampled_cycle=snapshot.cycle,
            accepted=accepted,
            acceptance_basis=basis,
            pre_snapshot=pre_snapshot,
            snapshot=snapshot,
        )
        self.offers.append(result)
        if track:
            self._record_obligation(result)
        return result

    async def offer_together(
        self, requests: Sequence[TransactionRequest], *, track: bool = True
    ) -> list[OfferResult]:
        """Offer several validated requests on the same rising edge.

        Each request must use a distinct single-cycle channel.  All requests
        are driven in the same falling-edge drive window, sampled at the next
        rising edge and released right after it, so same-cycle competition
        (s6+s4, urgentRead+s6, s4+urgentRead) can be observed without adding a
        second driver.
        """
        if not requests:
            raise ValueError("offer_together requires at least one request")
        channels = [request.channel for request in requests]
        if len(set(channels)) != len(channels):
            raise ValueError("offer_together: duplicate channel in one cycle")
        for request in requests:
            if not isinstance(request, TransactionRequest):
                raise TypeError(
                    "offer_together expects TransactionRequest built via build_*_request"
                )
            if request.channel not in PULSE_INPUT_CHANNELS:
                raise ValueError(
                    f"offer_together only drives single-cycle request channels, "
                    f"got {request.channel!r}"
                )
        offered_cycle = self.cycle
        await FallingEdge(self.clock)
        pre_snapshot = self.sample_outputs(cycle=self.cycle)
        for request in requests:
            self._apply_drive(request.channel, request.payload)
        snapshot = await self._wait_rise()
        for request in requests:
            self._apply_drive(
                request.channel, _zero_template(INPUT_SCHEMAS[request.channel])
            )
        results: list[OfferResult] = []
        for request in requests:
            if request.channel == "urgent_read_req":
                accepted = bool(snapshot.urgent_read_ready)
                basis = "urgent-read-ready"
            else:
                accepted = True
                basis = "sampled-edge"
            result = OfferResult(
                request=request,
                offered_cycle=offered_cycle,
                sampled_cycle=snapshot.cycle,
                accepted=accepted,
                acceptance_basis=basis,
                pre_snapshot=pre_snapshot,
                snapshot=snapshot,
            )
            self.offers.append(result)
            if track:
                self._record_obligation(result)
            results.append(result)
        return results

    async def _drive_cycle(
        self, channel: str, payload: Mapping[str, Any]
    ) -> OutputSnapshot:
        """Compatibility helper: build, offer and return the post-edge snapshot."""
        request = TransactionRequest(channel=channel, payload=dict(payload))
        result = await self.offer(request)
        return result.snapshot

    async def alloc_s6(self, task: Task, data_0: int, data_1: int) -> OutputSnapshot:
        """Single-cycle s6 allocation with two 256-bit data beats."""
        request = build_alloc_s6_request(task, data_0=data_0, data_1=data_1)
        return (await self.offer(request)).snapshot

    async def alloc_s4(
        self,
        task: Task,
        *,
        s_issueDat: int = 0,
        w_datRsp: int = 0,
        w_dbid: int = 0,
        w_comp: int = 0,
    ) -> OutputSnapshot:
        """Single-cycle s4 allocation with the four input state bits."""
        request = build_alloc_s4_request(
            task,
            s_issueDat=s_issueDat,
            w_datRsp=w_datRsp,
            w_dbid=w_dbid,
            w_comp=w_comp,
        )
        return (await self.offer(request)).snapshot

    async def send_urgent_read(
        self,
        *,
        set: int,
        bank: int,
        tag: int,
        tgtID: int,
        srcID: int,
        txnID: int,
        pCrdType: int,
    ) -> OutputSnapshot:
        request = build_urgent_read_request(
            set=set,
            bank=bank,
            tag=tag,
            tgtID=tgtID,
            srcID=srcID,
            txnID=txnID,
            pCrdType=pCrdType,
        )
        return (await self.offer(request)).snapshot

    async def send_sn_rxrsp(self, *, txnID: int, dbID: int, opcode: int) -> OutputSnapshot:
        request = build_sn_rxrsp_request(txnID=txnID, dbID=dbID, opcode=opcode)
        return (await self.offer(request)).snapshot

    async def send_rn_rxdat(
        self, *, txnID: int, resp: int, dataID: int, data: int
    ) -> OutputSnapshot:
        request = build_rn_rxdat_request(
            txnID=txnID, resp=resp, dataID=dataID, data=data
        )
        return (await self.offer(request)).snapshot

    async def send_rn_rxrsp(self, *, txnID: int) -> OutputSnapshot:
        request = build_rn_rxrsp_request(txnID=txnID)
        return (await self.offer(request)).snapshot

    # -- response wait --------------------------------------------------
    async def receive(
        self, kind: str, *, timeout_cycles: int = 16, require_ready: bool = True
    ) -> ResponseResult:
        """Wait for the first contract response on ``kind`` within a bound.

        Supported kinds: ``"txreq"`` and ``"txdat"`` (valid, and ready when
        ``require_ready`` is true) and ``"bypass"`` (either bypass channel
        valid).  The first matching drive-window snapshot is returned as the
        response; the wait never polls for a particular expected value and
        never advances past ``timeout_cycles`` rising edges before raising
        ``ResponseTimeoutError``.
        """
        if kind not in ("txreq", "txdat", "bypass"):
            raise ValueError(
                f"unknown response kind {kind!r}; expected 'txreq', 'txdat' or 'bypass'"
            )
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        last: OutputSnapshot | None = None
        for _ in range(timeout_cycles):
            await FallingEdge(self.clock)
            pre = self.sample_outputs(cycle=self.cycle + 1)
            last = pre
            if kind == "txreq":
                ready = pre.inputs["txreq_ready"]["ready"]
                hit = bool(pre.txreq["valid"] and (not require_ready or ready))
            elif kind == "txdat":
                ready = pre.inputs["txdat_ready"]["ready"]
                hit = bool(pre.txdat["valid"] and (not require_ready or ready))
            else:
                hit = bool(
                    pre.bypass_data_0["valid"] or pre.bypass_data_1["valid"]
                )
            if hit:
                post = await self._wait_rise()
                if kind == "bypass":
                    payload: dict[str, Any] = {
                        "bypass_data_0": dict(pre.bypass_data_0),
                        "bypass_data_1": dict(pre.bypass_data_1),
                    }
                else:
                    payload = dict(getattr(pre, kind))
                result = ResponseResult(
                    kind=kind,
                    payload=payload,
                    cycle=pre.cycle,
                    handshake=True,
                    snapshot=pre,
                    post_snapshot=post,
                )
                self.responses.append(result)
                return result
            await self._wait_rise()
        if kind == "txreq":
            detail = (
                f"last txreq.valid={last.txreq['valid']} "
                f"ready={last.inputs['txreq_ready']['ready']}"
                if last is not None
                else "no sample"
            )
        elif kind == "txdat":
            detail = (
                f"last txdat.valid={last.txdat['valid']} "
                f"ready={last.inputs['txdat_ready']['ready']}"
                if last is not None
                else "no sample"
            )
        else:
            detail = (
                f"last bypass.valid="
                f"{last.bypass_data_0['valid']}/{last.bypass_data_1['valid']}"
                if last is not None
                else "no sample"
            )
        raise ResponseTimeoutError(
            f"no {kind} response within {timeout_cycles} cycles ({detail})"
        )

    # -- end-of-transaction check ---------------------------------------
    async def finish(
        self,
        *,
        timeout_cycles: int = 16,
        observe_cycles: int = 2,
        expected_outstanding: int = 0,
        expect_quiet: bool = False,
    ) -> OutputSnapshot:
        """Bounded end check: verify obligation conservation and final window.

        Waits up to ``timeout_cycles`` rising edges for accepted allocation
        obligations to be observed as released; raises
        ``OutstandingObligationError`` if the count still differs from
        ``expected_outstanding``.  Then observes ``observe_cycles`` edges,
        optionally requiring txreq/txdat/bypass valid to stay low.  It never
        resets, fabricates responses or clears obligations to pass.
        """
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("timeout_cycles and observe_cycles must be >= 0")
        if expected_outstanding < 0:
            raise ValueError("expected_outstanding must be >= 0")
        waited = 0
        while (
            len(self.outstanding) > expected_outstanding
            and waited < timeout_cycles
        ):
            await self._wait_rise()
            waited += 1
        if len(self.outstanding) != expected_outstanding:
            pending = ", ".join(
                f"{record.channel}(uid={record.uid},set={record.identity.get('set')},"
                f"tag={record.identity.get('tag')},reqID={record.identity.get('reqID')})"
                for record in self.outstanding
            )
            raise OutstandingObligationError(
                f"expected {expected_outstanding} outstanding obligations, "
                f"found {len(self.outstanding)}: [{pending}]"
            )
        snapshot = self._last_snapshot
        for _ in range(observe_cycles):
            snapshot = await self._wait_rise()
            if expect_quiet:
                active: list[str] = []
                if snapshot.txreq["valid"]:
                    active.append("txreq.valid=1")
                if snapshot.txdat["valid"]:
                    active.append("txdat.valid=1")
                if snapshot.bypass_data_0["valid"] or snapshot.bypass_data_1["valid"]:
                    active.append("bypass.valid=1")
                if active:
                    raise AssertionError(
                        f"finish: expected quiet outputs at cycle {snapshot.cycle}, "
                        f"got {active}"
                    )
            if len(self.outstanding) != expected_outstanding:
                raise OutstandingObligationError(
                    f"outstanding obligation count changed during observe window: "
                    f"expected {expected_outstanding}, found {len(self.outstanding)}"
                )
        if snapshot is None:
            snapshot = self.sample_outputs()
        for channel in PULSE_INPUT_CHANNELS:
            if self._drive_state[channel]["valid"] != 0:
                raise RuntimeError(
                    f"finish: input {channel} valid stayed asserted"
                )
        return snapshot

    # -- level-driven inputs ---------------------------------------------
    def set_txreq_ready(self, value: int) -> None:
        self._apply_drive("txreq_ready", {"ready": _checked(value, W_BIT, "txreq_ready")})

    def set_txdat_ready(self, value: int) -> None:
        self._apply_drive("txdat_ready", {"ready": _checked(value, W_BIT, "txdat_ready")})

    def set_resp_info(
        self,
        index: int,
        *,
        valid: int,
        opcode: int,
        reqID: int,
        w_snpRsp: int,
        w_compdata: int,
    ) -> None:
        """Set one complete respInfo entry; missing/unknown/out-of-range fail."""
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < 16:
            raise ValueError(f"respInfo index out of range: {index!r}")
        state = deepcopy(self._drive_state["resp_info"])
        state[f"m{index}"] = {
            "valid": _checked(valid, W_BIT, "resp_info.valid"),
            "opcode": _checked(opcode, W_CHI_OPCODE, "resp_info.opcode"),
            "reqID": _checked(reqID, W_REQID, "resp_info.reqID"),
            "w_snpRsp": _checked(w_snpRsp, W_BIT, "resp_info.w_snpRsp"),
            "w_compdata": _checked(w_compdata, W_BIT, "resp_info.w_compdata"),
        }
        validated = validate_channel_payload("resp_info", state)
        self._apply_drive("resp_info", validated)

    # -- comparison ------------------------------------------------------
    def check(self, matrix_id: str, expected: Any, actual: Any) -> None:
        """Route one comparison through the framework ``ut_check`` scoreboard."""
        if self._check is None:
            raise RuntimeError(
                "MemUnitEnv was constructed without a comparator; "
                "register the env fixture with ut_check"
            )
        self._check(matrix_id, expected=expected, actual=actual)

    def check_mem_info(
        self,
        matrix_id: str,
        expected: Sequence[Mapping[str, int]],
        snapshot: OutputSnapshot,
    ) -> None:
        self.check(matrix_id, expected=list(expected), actual=snapshot.mem_info_dicts())

    def check_txreq(
        self, matrix_id: str, expected: Mapping[str, int], snapshot: OutputSnapshot
    ) -> None:
        self.check(matrix_id, expected=dict(expected), actual=dict(snapshot.txreq))

    def check_txdat(
        self, matrix_id: str, expected: Mapping[str, int], snapshot: OutputSnapshot
    ) -> None:
        self.check(matrix_id, expected=dict(expected), actual=dict(snapshot.txdat))

    def check_output_widths(self, snapshot: OutputSnapshot | None = None) -> list[str]:
        """Compare bound readable widths with the derived spec widths.

        Returns one entry per missing or clipped output leaf; an empty list
        means every bound output matches the derived width and the full value
        is compared.  Clipped bits are reported separately and never folded
        into a zero-filled comparison.
        """
        snapshot = snapshot if snapshot is not None else self.sample_outputs()
        gaps: list[str] = []
        for path, (port_name, spec_width) in sorted(output_width_table().items()):
            actual_width = snapshot.widths.get(path)
            if actual_width is None:
                gaps.append(f"{port_name}: not observable")
            elif actual_width != spec_width:
                gaps.append(
                    f"{port_name}: bound width {actual_width} != spec width {spec_width}"
                )
        return gaps
