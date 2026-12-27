"""Transaction environment for llc/refill_unit (top module: RefillUnit).

Contract sources (both inferred from the staged RTL, document_mode=derive):

* ``ut_project/docs/spec/design/refill_unit.md``
* ``ut_project/docs/spec/verification/refill_unit.md``

Responsibilities
----------------
1. Bind every real DUT port through Toffee ``Bundle`` after checking that the
   pin exists, its direction metadata matches the contract and every pin is
   claimed exactly once.  Missing pins or duplicate ownership are errors.
2. Own the single driver for all input channels (``PinDriver``) and the single
   sampling point for all output channels (``sample_outputs``).  Tests describe
   transactions and never drive or poll physical pins.
3. Advance the clock through one ``Execution`` holding
   ``XCommClockBackend(dut)``; ``step`` drives all same-cycle channels at once
   and samples outputs after the rising edge that accepts them.
4. Expose an immutable ``OutputSnapshot`` and one comparison path
   (``compare`` for known-answer checks, ``check_ut`` for matrix cells) so
   environment selftests and later DUT scenarios share the same decoder.

Why a per-cycle driver instead of generic Toffee channel drivers: the DUT has
no ready/valid handshake on alloc/read/response/bypass channels; every input
is sampled at the same rising edge and several channels may legally fire in
one cycle (e.g. read + alloc + matching response).  Its issue output is a
combinational function of registered state with ``io_out_ready`` tied high.
A single cycle driver that claims every pin once expresses that contract;
independent ready/valid drivers cannot co-drive one cycle safely.

Port ownership: the environment drives every input pin except ``clock``;
``clock`` is owned by ``XCommClockBackend``.  Every output pin is only read
through ``outputs.sample()``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .backend import RefillClockBackend as XCommClockBackend
from toffee import (
    Bundle,
    CombStable,
    Execution,
    Field,
    RisingEdge,
    Scoreboard,
)

from suites.cache.llc.testbenches.refill_unit.coverage.monitor import CoverageMonitor


# ---------------------------------------------------------------------------
# Port metadata (specification widths from the design spec)
# ---------------------------------------------------------------------------

TASK_WIDTHS: dict[str, int] = {
    "set": 13,
    "bank": 2,
    "tag": 27,
    "off": 6,
    "size": 3,
    "refillTask": 1,
    "bufID": 4,
    "reqID": 12,
    "replSnp": 1,
    "snpVec_0": 1,
    "tgtID": 11,
    "srcID": 11,
    "txnID": 12,
    "dbID": 12,
    "fwdNID": 11,
    "fwdTxnID": 12,
    "chiOpcode": 7,
    "resp": 3,
    "fwdState": 3,
    "pCrdType": 4,
    "retToSrc": 1,
    "doNotGoToSD": 1,
    "expCompAck": 1,
    "allowRetry": 1,
    "order": 2,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 1,
    "memAttr_ewa": 1,
    "snpAttr": 1,
}

TASK_FIELDS: tuple[str, ...] = tuple(TASK_WIDTHS)
# io_alloc_bits_task_* has every field except refillTask (not an alloc input).
ALLOC_TASK_FIELDS: tuple[str, ...] = tuple(
    field for field in TASK_FIELDS if field != "refillTask"
)


def _build_input_port_specs() -> dict[str, int]:
    specs: dict[str, int] = {
        "reset": 1,
        "io_alloc_valid": 1,
        "io_alloc_bits_state_w_snpRsp": 1,
        "io_alloc_bits_isWrite": 1,
        "io_task_ready": 1,
        "io_respData_valid": 1,
        "io_respData_bits_txnID": 12,
        "io_respData_bits_opcode": 7,
        "io_respData_bits_resp": 3,
        "io_respData_bits_srcID": 11,
        "io_respData_bits_dataID": 2,
        "io_respData_bits_data_data": 256,
        "io_resp_valid": 1,
        "io_resp_bits_txnID": 12,
        "io_resp_bits_opcode": 7,
        "io_resp_bits_srcID": 11,
        "io_snRespData_valid": 1,
        "io_snRespData_bits_txnID": 12,
        "io_snRespData_bits_opcode": 7,
        "io_snRespData_bits_resp": 3,
        "io_snRespData_bits_srcID": 11,
        "io_snRespData_bits_dataID": 2,
        "io_snRespData_bits_data_data": 256,
        "io_bypassData_0_valid": 1,
        "io_bypassData_0_bits_txnID": 12,
        "io_bypassData_0_bits_data_data": 256,
        "io_bypassData_1_valid": 1,
        "io_bypassData_1_bits_txnID": 12,
        "io_bypassData_1_bits_data_data": 256,
        "io_read_valid": 1,
        "io_read_bits_id": 4,
    }
    for field in ALLOC_TASK_FIELDS:
        specs[f"io_alloc_bits_task_{field}"] = TASK_WIDTHS[field]
    return specs


def _build_output_port_specs() -> dict[str, int]:
    specs: dict[str, int] = {
        "io_task_valid": 1,
        "io_data_data_0_data": 256,
        "io_data_data_1_data": 256,
    }
    for field in TASK_FIELDS:
        specs[f"io_task_bits_{field}"] = TASK_WIDTHS[field]
    for index in range(16):
        specs[f"io_refillInfo_{index}_valid"] = 1
        specs[f"io_refillInfo_{index}_bits_set"] = 13
        specs[f"io_refillInfo_{index}_bits_tag"] = 27
        specs[f"io_refillInfo_{index}_bits_reqID"] = 12
    return specs


INPUT_PORT_SPECS: dict[str, int] = _build_input_port_specs()
OUTPUT_PORT_SPECS: dict[str, int] = _build_output_port_specs()
CLOCK_PORT_WIDTH = 1
DEFAULT_INPUTS: dict[str, int] = {name: 0 for name in INPUT_PORT_SPECS}

# Logical transaction fields, ordered and width-bounded from the spec.
# Optional fields default to zero; ``valid`` defaults to one.  Required fields
# are enforced at the public API boundary (unknown and missing keys error).
ALLOC_FIELD_ORDER: tuple[str, ...] = (
    "valid",
    "state_w_snpRsp",
    "isWrite",
    *ALLOC_TASK_FIELDS,
)
ALLOC_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "state_w_snpRsp": 1,
    "isWrite": 1,
    **{field_name: TASK_WIDTHS[field_name] for field_name in ALLOC_TASK_FIELDS},
}
ALLOC_OPTIONAL_FIELDS = frozenset(ALLOC_FIELD_ORDER)
ALLOC_REQUIRED_FIELDS: tuple[str, ...] = ("set", "tag", "reqID")

RESP_DATA_FIELD_ORDER: tuple[str, ...] = (
    "valid",
    "txnID",
    "opcode",
    "resp",
    "srcID",
    "dataID",
    "data",
)
RESP_DATA_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "txnID": 12,
    "opcode": 7,
    "resp": 3,
    "srcID": 11,
    "dataID": 2,
    "data": 256,
}
RESP_DATA_FIELDS = frozenset(RESP_DATA_FIELD_ORDER)
RESP_DATA_REQUIRED_FIELDS: tuple[str, ...] = ("txnID", "dataID", "data")

RESP_FIELD_ORDER: tuple[str, ...] = ("valid", "txnID", "opcode", "srcID")
RESP_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "txnID": 12,
    "opcode": 7,
    "srcID": 11,
}
RESP_FIELDS = frozenset(RESP_FIELD_ORDER)
RESP_REQUIRED_FIELDS: tuple[str, ...] = ("txnID",)

BYPASS_FIELDS = frozenset({"ch0", "ch1"})
BYPASS_CHANNEL_FIELD_ORDER: tuple[str, ...] = ("valid", "txnID", "data")
BYPASS_CHANNEL_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "txnID": 12,
    "data": 256,
}
BYPASS_CHANNEL_FIELDS = frozenset(BYPASS_CHANNEL_FIELD_ORDER)
BYPASS_CHANNEL_REQUIRED_FIELDS: tuple[str, ...] = ("txnID", "data")

READ_FIELD_ORDER: tuple[str, ...] = ("valid", "id")
READ_FIELD_WIDTHS: dict[str, int] = {"valid": 1, "id": 4}
READ_FIELDS = frozenset(READ_FIELD_ORDER)
READ_REQUIRED_FIELDS: tuple[str, ...] = ("id",)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class PortBindingError(RuntimeError):
    """A required port is missing, has the wrong direction, or has no metadata."""


class DriverConflictError(RuntimeError):
    """One input pin would be driven by two channels in the same clock cycle."""


class DriverValueError(ValueError):
    """An input channel value is unknown, out of range, or malformed."""


class UnknownFieldError(DriverValueError):
    """A transaction payload contains a field the DUT contract does not accept."""


class MissingFieldError(DriverValueError):
    """A transaction payload omits a field the DUT contract requires."""


class RangeValueError(DriverValueError):
    """A transaction field is not an unsigned value within its specification width."""


class ResponseTimeoutError(RuntimeError):
    """A bounded response wait expired before any response was offered."""


class OutstandingTransactionError(RuntimeError):
    """``finish`` found accepted transactions without their expected response."""


class UnexpectedResponseError(RuntimeError):
    """``finish`` found an output response that was not expected to remain."""


def _validate_fields(
    kind: str,
    payload: Mapping[str, Any],
    *,
    widths: Mapping[str, int],
    required: tuple[str, ...] = (),
) -> dict[str, int]:
    """Validate one transaction payload before any physical pin is driven.

    Unknown keys, missing required keys and values outside the unsigned spec
    width are rejected.  Optional fields are not filled here; the caller's
    normalizer applies the documented protocol default so the returned request
    record is explicit and independent of the DUT.
    """
    if not isinstance(payload, Mapping):
        raise DriverValueError(
            f"{kind} payload must be a mapping, got {type(payload).__name__}"
        )
    unknown = sorted(set(payload) - set(widths))
    if unknown:
        raise UnknownFieldError(f"unknown {kind} field(s): {unknown}")
    missing = [name for name in required if name not in payload]
    if missing:
        raise MissingFieldError(f"missing required {kind} field(s): {missing}")
    checked: dict[str, int] = {}
    for name, value in payload.items():
        width = widths[name]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise RangeValueError(
                f"{kind} field {name!r} value {value!r} is not an unsigned "
                f"{width}-bit integer"
            )
        checked[name] = value
    return checked


def _validate_level(name: str, value: Any) -> int:
    if type(value) is not int or value not in (0, 1):
        raise RangeValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


def _validate_count(name: str, value: Any, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise RangeValueError(
            f"{name} must be an integer >= {minimum}, got {value!r}"
        )
    return value


# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RefillInfo:
    """One ``io_refillInfo_<idx>`` mirror."""

    valid: int
    set: int
    tag: int
    reqID: int


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable sample of every observable output at one stable point.

    ``widths`` records the actual readable width of every sampled field at this
    sample (logical keys such as ``task.set``, ``data0``, ``refill.0.valid``),
    separate from the specification precision used to build independent
    expected values.
    """

    task_valid: int
    task: Mapping[str, int]
    data0: int
    data1: int
    refill: tuple[RefillInfo, ...]
    widths: Mapping[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_valid": self.task_valid,
            "task": dict(self.task),
            "data0": self.data0,
            "data1": self.data1,
            "refill": [asdict(item) for item in self.refill],
        }

    def width_of(self, name: str) -> int:
        """Actual width recorded for one logical field at this sample."""
        try:
            return self.widths[name]
        except KeyError:
            raise KeyError(f"no sampled width recorded for {name!r}") from None


@dataclass(frozen=True)
class ResetObservation:
    """Snapshots around one asynchronous reset assertion/hold/release."""

    immediate: OutputSnapshot
    held: tuple[OutputSnapshot, ...]
    released: OutputSnapshot


@dataclass(frozen=True)
class TransactionResult:
    """One offered transaction: request -> accepted edge -> response snapshot.

    ``request`` holds the normalized spec-precision fields that were driven;
    ``accepted`` records whether a valid channel was sampled at the accepting
    rising edge (inputs have no ready); ``response`` is the immutable output
    snapshot sampled after that edge; ``outstanding`` lists still-open response
    obligations.
    """

    kind: str
    cycle: int
    request: Mapping[str, Any]
    accepted: bool
    accepted_channels: tuple[str, ...]
    reason: str
    response: OutputSnapshot
    outstanding: tuple[str, ...]

    @property
    def sampled_widths(self) -> Mapping[str, int]:
        return self.response.widths


@dataclass(frozen=True)
class TaskResponse:
    """First ``io_task`` response observed, optionally handshaken."""

    cycle: int
    valid: int
    ready: int
    accepted: bool
    task: Mapping[str, int]
    data0: int
    data1: int
    widths: Mapping[str, int]
    offered: OutputSnapshot
    after: OutputSnapshot
    resolved_obligations: tuple[str, ...]

    @property
    def reqID(self) -> int:
        return self.task["reqID"]

    @property
    def bufID(self) -> int:
        return self.task["bufID"]


@dataclass(frozen=True)
class FinishReport:
    """Result of the explicit end-of-transaction settlement check."""

    finished: bool
    cycle: int
    observations: tuple[OutputSnapshot, ...]
    current: OutputSnapshot
    outstanding: tuple[str, ...]
    task_responses_observed: int
    task_responses_accepted: int


SPEC_SAMPLE_WIDTHS: dict[str, int] = {
    "task_valid": 1,
    "data0": 256,
    "data1": 256,
    **{f"task.{name}": width for name, width in TASK_WIDTHS.items()},
    **{
        f"refill.{index}.{name}": width
        for index in range(16)
        for name, width in (("valid", 1), ("set", 13), ("tag", 27), ("reqID", 12))
    },
}


# ---------------------------------------------------------------------------
# Pin metadata helpers
# ---------------------------------------------------------------------------


def _direction_markers() -> tuple[set[Any], set[Any]]:
    """Return metadata markers that mean input and output for an XData pin."""

    try:
        from suites.cache.llc.dut.refill_unit import xsp as _xsp  # type: ignore
    except Exception:  # pragma: no cover - only used if package import fails
        _xsp = None
    in_markers: set[Any] = set()
    out_markers: set[Any] = set()
    if _xsp is not None:
        for attr, bucket in (
            ("XData_In", in_markers),
            ("XData_Out", out_markers),
            ("IOType_Input", in_markers),
            ("IOType_Output", out_markers),
        ):
            marker = getattr(_xsp, attr, None)
            if marker is not None:
                bucket.add(marker)
    return in_markers, out_markers


def _pin_direction(pin: Any, name: str) -> str:
    cls = type(pin)
    in_markers, out_markers = _direction_markers()
    for marker in (getattr(cls, "In", None), getattr(cls, "InOut", None)):
        if marker is not None:
            in_markers.add(marker)
    for marker in (getattr(cls, "Out", None),):
        if marker is not None:
            out_markers.add(marker)
    io_type = getattr(pin, "mIOType", None)
    if io_type is None:
        raise PortBindingError(f"port {name!r} exposes no direction metadata")
    if io_type in in_markers:
        return "in"
    if io_type in out_markers:
        return "out"
    raise PortBindingError(
        f"port {name!r} has unrecognised direction metadata {io_type!r}"
    )


def _pin_width(pin: Any, name: str) -> int:
    width = getattr(pin, "mWidth", None)
    if isinstance(width, int) and width > 0:
        return width
    # Picker emits XData(0, ...) for scalar (1-bit) ports; ``W()`` is the
    # normalized native width used by xspcomm's own value helpers.
    w_method = getattr(pin, "W", None)
    if callable(w_method):
        try:
            reported = w_method()
        except Exception:
            reported = None
        if isinstance(reported, int) and reported > 0:
            return reported
    if width == 0:
        return 1
    raise PortBindingError(f"port {name!r} exposes invalid width metadata {width!r}")


# ---------------------------------------------------------------------------
# Single driver
# ---------------------------------------------------------------------------


class PinDriver:
    """Single owner for every input pin of one refill_unit DUT instance.

    ``begin_cycle`` starts a fresh ownership scope; ``claim`` validates a
    channel payload (known pin, unsigned width-bounded integer, no pin already
    claimed in this cycle) and returns the flattened pin values; ``drive``
    applies the complete input bundle (unspecified pins idle at zero).
    """

    def __init__(self, inputs: Bundle, specs: Mapping[str, int]):
        self._inputs = inputs
        self._specs = specs
        self._claimed: dict[str, str] = {}

    def begin_cycle(self) -> None:
        self._claimed.clear()

    @property
    def claimed(self) -> Mapping[str, str]:
        return dict(self._claimed)

    def claim(self, channel: str, payload: Mapping[str, int]) -> dict[str, int]:
        for pin in payload:
            if pin not in self._specs:
                raise DriverValueError(
                    f"unknown input port {pin!r} for channel {channel!r}"
                )
        for pin, value in payload.items():
            width = self._specs[pin]
            if type(value) is not int or not 0 <= value < (1 << width):
                raise DriverValueError(
                    f"channel {channel!r} pin {pin} value {value!r} is not an "
                    f"unsigned {width}-bit integer"
                )
        for pin in payload:
            owner = self._claimed.get(pin)
            if owner is not None:
                raise DriverConflictError(
                    f"input pin {pin!r} already driven by channel {owner!r} in "
                    f"this cycle; channel {channel!r} conflicts"
                )
        for pin in payload:
            self._claimed[pin] = channel
        return dict(payload)

    def drive(self, payload: Mapping[str, int]) -> None:
        values = dict(DEFAULT_INPUTS)
        values.update(payload)
        self._inputs.drive(values)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class RefillEnv:
    """Own one real refill_unit DUT and expose its transaction interface."""

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Any = None,
        enable_functional_coverage: bool = False,
    ):
        self._dut = dut
        self._ut_check = ut_check
        self._coverage = (
            CoverageMonitor() if enable_functional_coverage else None
        )
        self._backend: XCommClockBackend | None = None
        self._execution: Execution | None = None
        self._started = False
        self._claimed_pins: set[str] = set()
        self._bound_widths: dict[str, int] = {}
        self.width_issues: list[tuple[str, int, int]] = []
        self._cycle = 0
        self._obligations: dict[tuple[str, int], int] = {}
        self._tasks_observed = 0
        self._tasks_accepted = 0

        self._validate_and_bind_ports(dut)
        self.driver = PinDriver(self.inputs, INPUT_PORT_SPECS)

    # -- binding and ownership ------------------------------------------------

    def _check_port(self, dut: Any, name: str, width: int, direction: str) -> None:
        if not hasattr(dut, name):
            raise PortBindingError(f"missing DUT port {name!r}")
        pin = getattr(dut, name)
        actual_direction = _pin_direction(pin, name)
        if actual_direction != direction:
            raise PortBindingError(
                f"port {name!r} direction {actual_direction!r} does not match "
                f"contract {direction!r}"
            )
        actual_width = _pin_width(pin, name)
        self._bound_widths[name] = actual_width
        if actual_width != width:
            self.width_issues.append((name, width, actual_width))

    def _claim_pin(self, name: str) -> None:
        if name in self._claimed_pins:
            raise DriverConflictError(f"port {name!r} claimed more than once")
        self._claimed_pins.add(name)

    def _validate_and_bind_ports(self, dut: Any) -> None:
        if not hasattr(dut, "clock"):
            raise PortBindingError("missing DUT clock port")
        clock_direction = _pin_direction(dut.clock, "clock")
        if clock_direction != "in":
            raise PortBindingError(
                f"clock direction {clock_direction!r} does not match 'in'"
            )
        clock_width = _pin_width(dut.clock, "clock")
        self._bound_widths["clock"] = clock_width
        if clock_width != CLOCK_PORT_WIDTH:
            self.width_issues.append(("clock", CLOCK_PORT_WIDTH, clock_width))
        self._claim_pin("clock")

        for name, width in INPUT_PORT_SPECS.items():
            self._check_port(dut, name, width, "in")
        for name, width in OUTPUT_PORT_SPECS.items():
            self._check_port(dut, name, width, "out")

        self.inputs = Bundle.bind(
            dut,
            {
                "reset": Field("reset", width=1),
                "io_alloc_valid": Field("io_alloc_valid", width=1),
                "io_alloc_bits_state_w_snpRsp": Field(
                    "io_alloc_bits_state_w_snpRsp", width=1
                ),
                "io_alloc_bits_isWrite": Field(
                    "io_alloc_bits_isWrite", width=1
                ),
                "io_alloc_bits_task_set": Field(
                    "io_alloc_bits_task_set", width=13
                ),
                "io_alloc_bits_task_bank": Field(
                    "io_alloc_bits_task_bank", width=2
                ),
                "io_alloc_bits_task_tag": Field(
                    "io_alloc_bits_task_tag", width=27
                ),
                "io_alloc_bits_task_off": Field(
                    "io_alloc_bits_task_off", width=6
                ),
                "io_alloc_bits_task_size": Field(
                    "io_alloc_bits_task_size", width=3
                ),
                "io_alloc_bits_task_bufID": Field(
                    "io_alloc_bits_task_bufID", width=4
                ),
                "io_alloc_bits_task_reqID": Field(
                    "io_alloc_bits_task_reqID", width=12
                ),
                "io_alloc_bits_task_replSnp": Field(
                    "io_alloc_bits_task_replSnp", width=1
                ),
                "io_alloc_bits_task_snpVec_0": Field(
                    "io_alloc_bits_task_snpVec_0", width=1
                ),
                "io_alloc_bits_task_tgtID": Field(
                    "io_alloc_bits_task_tgtID", width=11
                ),
                "io_alloc_bits_task_srcID": Field(
                    "io_alloc_bits_task_srcID", width=11
                ),
                "io_alloc_bits_task_txnID": Field(
                    "io_alloc_bits_task_txnID", width=12
                ),
                "io_alloc_bits_task_dbID": Field(
                    "io_alloc_bits_task_dbID", width=12
                ),
                "io_alloc_bits_task_fwdNID": Field(
                    "io_alloc_bits_task_fwdNID", width=11
                ),
                "io_alloc_bits_task_fwdTxnID": Field(
                    "io_alloc_bits_task_fwdTxnID", width=12
                ),
                "io_alloc_bits_task_chiOpcode": Field(
                    "io_alloc_bits_task_chiOpcode", width=7
                ),
                "io_alloc_bits_task_resp": Field(
                    "io_alloc_bits_task_resp", width=3
                ),
                "io_alloc_bits_task_fwdState": Field(
                    "io_alloc_bits_task_fwdState", width=3
                ),
                "io_alloc_bits_task_pCrdType": Field(
                    "io_alloc_bits_task_pCrdType", width=4
                ),
                "io_alloc_bits_task_retToSrc": Field(
                    "io_alloc_bits_task_retToSrc", width=1
                ),
                "io_alloc_bits_task_doNotGoToSD": Field(
                    "io_alloc_bits_task_doNotGoToSD", width=1
                ),
                "io_alloc_bits_task_expCompAck": Field(
                    "io_alloc_bits_task_expCompAck", width=1
                ),
                "io_alloc_bits_task_allowRetry": Field(
                    "io_alloc_bits_task_allowRetry", width=1
                ),
                "io_alloc_bits_task_order": Field(
                    "io_alloc_bits_task_order", width=2
                ),
                "io_alloc_bits_task_memAttr_allocate": Field(
                    "io_alloc_bits_task_memAttr_allocate", width=1
                ),
                "io_alloc_bits_task_memAttr_cacheable": Field(
                    "io_alloc_bits_task_memAttr_cacheable", width=1
                ),
                "io_alloc_bits_task_memAttr_device": Field(
                    "io_alloc_bits_task_memAttr_device", width=1
                ),
                "io_alloc_bits_task_memAttr_ewa": Field(
                    "io_alloc_bits_task_memAttr_ewa", width=1
                ),
                "io_alloc_bits_task_snpAttr": Field(
                    "io_alloc_bits_task_snpAttr", width=1
                ),
                "io_task_ready": Field("io_task_ready", width=1),
                "io_respData_valid": Field("io_respData_valid", width=1),
                "io_respData_bits_txnID": Field(
                    "io_respData_bits_txnID", width=12
                ),
                "io_respData_bits_opcode": Field(
                    "io_respData_bits_opcode", width=7
                ),
                "io_respData_bits_resp": Field(
                    "io_respData_bits_resp", width=3
                ),
                "io_respData_bits_srcID": Field(
                    "io_respData_bits_srcID", width=11
                ),
                "io_respData_bits_dataID": Field(
                    "io_respData_bits_dataID", width=2
                ),
                "io_respData_bits_data_data": Field(
                    "io_respData_bits_data_data", width=256
                ),
                "io_resp_valid": Field("io_resp_valid", width=1),
                "io_resp_bits_txnID": Field("io_resp_bits_txnID", width=12),
                "io_resp_bits_opcode": Field("io_resp_bits_opcode", width=7),
                "io_resp_bits_srcID": Field("io_resp_bits_srcID", width=11),
                "io_snRespData_valid": Field("io_snRespData_valid", width=1),
                "io_snRespData_bits_txnID": Field(
                    "io_snRespData_bits_txnID", width=12
                ),
                "io_snRespData_bits_opcode": Field(
                    "io_snRespData_bits_opcode", width=7
                ),
                "io_snRespData_bits_resp": Field(
                    "io_snRespData_bits_resp", width=3
                ),
                "io_snRespData_bits_srcID": Field(
                    "io_snRespData_bits_srcID", width=11
                ),
                "io_snRespData_bits_dataID": Field(
                    "io_snRespData_bits_dataID", width=2
                ),
                "io_snRespData_bits_data_data": Field(
                    "io_snRespData_bits_data_data", width=256
                ),
                "io_bypassData_0_valid": Field(
                    "io_bypassData_0_valid", width=1
                ),
                "io_bypassData_0_bits_txnID": Field(
                    "io_bypassData_0_bits_txnID", width=12
                ),
                "io_bypassData_0_bits_data_data": Field(
                    "io_bypassData_0_bits_data_data", width=256
                ),
                "io_bypassData_1_valid": Field(
                    "io_bypassData_1_valid", width=1
                ),
                "io_bypassData_1_bits_txnID": Field(
                    "io_bypassData_1_bits_txnID", width=12
                ),
                "io_bypassData_1_bits_data_data": Field(
                    "io_bypassData_1_bits_data_data", width=256
                ),
                "io_read_valid": Field("io_read_valid", width=1),
                "io_read_bits_id": Field("io_read_bits_id", width=4),
            },
        )
        self.outputs = Bundle.bind(
            dut,
            {
                "io_task_valid": Field("io_task_valid", width=1),
                "io_task_bits_set": Field("io_task_bits_set", width=13),
                "io_task_bits_bank": Field("io_task_bits_bank", width=2),
                "io_task_bits_tag": Field("io_task_bits_tag", width=27),
                "io_task_bits_off": Field("io_task_bits_off", width=6),
                "io_task_bits_size": Field("io_task_bits_size", width=3),
                "io_task_bits_refillTask": Field(
                    "io_task_bits_refillTask", width=1
                ),
                "io_task_bits_bufID": Field("io_task_bits_bufID", width=4),
                "io_task_bits_reqID": Field("io_task_bits_reqID", width=12),
                "io_task_bits_replSnp": Field(
                    "io_task_bits_replSnp", width=1
                ),
                "io_task_bits_snpVec_0": Field(
                    "io_task_bits_snpVec_0", width=1
                ),
                "io_task_bits_tgtID": Field("io_task_bits_tgtID", width=11),
                "io_task_bits_srcID": Field("io_task_bits_srcID", width=11),
                "io_task_bits_txnID": Field("io_task_bits_txnID", width=12),
                "io_task_bits_dbID": Field("io_task_bits_dbID", width=12),
                "io_task_bits_fwdNID": Field("io_task_bits_fwdNID", width=11),
                "io_task_bits_fwdTxnID": Field(
                    "io_task_bits_fwdTxnID", width=12
                ),
                "io_task_bits_chiOpcode": Field(
                    "io_task_bits_chiOpcode", width=7
                ),
                "io_task_bits_resp": Field("io_task_bits_resp", width=3),
                "io_task_bits_fwdState": Field(
                    "io_task_bits_fwdState", width=3
                ),
                "io_task_bits_pCrdType": Field(
                    "io_task_bits_pCrdType", width=4
                ),
                "io_task_bits_retToSrc": Field(
                    "io_task_bits_retToSrc", width=1
                ),
                "io_task_bits_doNotGoToSD": Field(
                    "io_task_bits_doNotGoToSD", width=1
                ),
                "io_task_bits_expCompAck": Field(
                    "io_task_bits_expCompAck", width=1
                ),
                "io_task_bits_allowRetry": Field(
                    "io_task_bits_allowRetry", width=1
                ),
                "io_task_bits_order": Field("io_task_bits_order", width=2),
                "io_task_bits_memAttr_allocate": Field(
                    "io_task_bits_memAttr_allocate", width=1
                ),
                "io_task_bits_memAttr_cacheable": Field(
                    "io_task_bits_memAttr_cacheable", width=1
                ),
                "io_task_bits_memAttr_device": Field(
                    "io_task_bits_memAttr_device", width=1
                ),
                "io_task_bits_memAttr_ewa": Field(
                    "io_task_bits_memAttr_ewa", width=1
                ),
                "io_task_bits_snpAttr": Field(
                    "io_task_bits_snpAttr", width=1
                ),
                "io_data_data_0_data": Field(
                    "io_data_data_0_data", width=256
                ),
                "io_data_data_1_data": Field(
                    "io_data_data_1_data", width=256
                ),
                "io_refillInfo_0_valid": Field(
                    "io_refillInfo_0_valid", width=1
                ),
                "io_refillInfo_0_bits_set": Field(
                    "io_refillInfo_0_bits_set", width=13
                ),
                "io_refillInfo_0_bits_tag": Field(
                    "io_refillInfo_0_bits_tag", width=27
                ),
                "io_refillInfo_0_bits_reqID": Field(
                    "io_refillInfo_0_bits_reqID", width=12
                ),
                "io_refillInfo_1_valid": Field(
                    "io_refillInfo_1_valid", width=1
                ),
                "io_refillInfo_1_bits_set": Field(
                    "io_refillInfo_1_bits_set", width=13
                ),
                "io_refillInfo_1_bits_tag": Field(
                    "io_refillInfo_1_bits_tag", width=27
                ),
                "io_refillInfo_1_bits_reqID": Field(
                    "io_refillInfo_1_bits_reqID", width=12
                ),
                "io_refillInfo_2_valid": Field(
                    "io_refillInfo_2_valid", width=1
                ),
                "io_refillInfo_2_bits_set": Field(
                    "io_refillInfo_2_bits_set", width=13
                ),
                "io_refillInfo_2_bits_tag": Field(
                    "io_refillInfo_2_bits_tag", width=27
                ),
                "io_refillInfo_2_bits_reqID": Field(
                    "io_refillInfo_2_bits_reqID", width=12
                ),
                "io_refillInfo_3_valid": Field(
                    "io_refillInfo_3_valid", width=1
                ),
                "io_refillInfo_3_bits_set": Field(
                    "io_refillInfo_3_bits_set", width=13
                ),
                "io_refillInfo_3_bits_tag": Field(
                    "io_refillInfo_3_bits_tag", width=27
                ),
                "io_refillInfo_3_bits_reqID": Field(
                    "io_refillInfo_3_bits_reqID", width=12
                ),
                "io_refillInfo_4_valid": Field(
                    "io_refillInfo_4_valid", width=1
                ),
                "io_refillInfo_4_bits_set": Field(
                    "io_refillInfo_4_bits_set", width=13
                ),
                "io_refillInfo_4_bits_tag": Field(
                    "io_refillInfo_4_bits_tag", width=27
                ),
                "io_refillInfo_4_bits_reqID": Field(
                    "io_refillInfo_4_bits_reqID", width=12
                ),
                "io_refillInfo_5_valid": Field(
                    "io_refillInfo_5_valid", width=1
                ),
                "io_refillInfo_5_bits_set": Field(
                    "io_refillInfo_5_bits_set", width=13
                ),
                "io_refillInfo_5_bits_tag": Field(
                    "io_refillInfo_5_bits_tag", width=27
                ),
                "io_refillInfo_5_bits_reqID": Field(
                    "io_refillInfo_5_bits_reqID", width=12
                ),
                "io_refillInfo_6_valid": Field(
                    "io_refillInfo_6_valid", width=1
                ),
                "io_refillInfo_6_bits_set": Field(
                    "io_refillInfo_6_bits_set", width=13
                ),
                "io_refillInfo_6_bits_tag": Field(
                    "io_refillInfo_6_bits_tag", width=27
                ),
                "io_refillInfo_6_bits_reqID": Field(
                    "io_refillInfo_6_bits_reqID", width=12
                ),
                "io_refillInfo_7_valid": Field(
                    "io_refillInfo_7_valid", width=1
                ),
                "io_refillInfo_7_bits_set": Field(
                    "io_refillInfo_7_bits_set", width=13
                ),
                "io_refillInfo_7_bits_tag": Field(
                    "io_refillInfo_7_bits_tag", width=27
                ),
                "io_refillInfo_7_bits_reqID": Field(
                    "io_refillInfo_7_bits_reqID", width=12
                ),
                "io_refillInfo_8_valid": Field(
                    "io_refillInfo_8_valid", width=1
                ),
                "io_refillInfo_8_bits_set": Field(
                    "io_refillInfo_8_bits_set", width=13
                ),
                "io_refillInfo_8_bits_tag": Field(
                    "io_refillInfo_8_bits_tag", width=27
                ),
                "io_refillInfo_8_bits_reqID": Field(
                    "io_refillInfo_8_bits_reqID", width=12
                ),
                "io_refillInfo_9_valid": Field(
                    "io_refillInfo_9_valid", width=1
                ),
                "io_refillInfo_9_bits_set": Field(
                    "io_refillInfo_9_bits_set", width=13
                ),
                "io_refillInfo_9_bits_tag": Field(
                    "io_refillInfo_9_bits_tag", width=27
                ),
                "io_refillInfo_9_bits_reqID": Field(
                    "io_refillInfo_9_bits_reqID", width=12
                ),
                "io_refillInfo_10_valid": Field(
                    "io_refillInfo_10_valid", width=1
                ),
                "io_refillInfo_10_bits_set": Field(
                    "io_refillInfo_10_bits_set", width=13
                ),
                "io_refillInfo_10_bits_tag": Field(
                    "io_refillInfo_10_bits_tag", width=27
                ),
                "io_refillInfo_10_bits_reqID": Field(
                    "io_refillInfo_10_bits_reqID", width=12
                ),
                "io_refillInfo_11_valid": Field(
                    "io_refillInfo_11_valid", width=1
                ),
                "io_refillInfo_11_bits_set": Field(
                    "io_refillInfo_11_bits_set", width=13
                ),
                "io_refillInfo_11_bits_tag": Field(
                    "io_refillInfo_11_bits_tag", width=27
                ),
                "io_refillInfo_11_bits_reqID": Field(
                    "io_refillInfo_11_bits_reqID", width=12
                ),
                "io_refillInfo_12_valid": Field(
                    "io_refillInfo_12_valid", width=1
                ),
                "io_refillInfo_12_bits_set": Field(
                    "io_refillInfo_12_bits_set", width=13
                ),
                "io_refillInfo_12_bits_tag": Field(
                    "io_refillInfo_12_bits_tag", width=27
                ),
                "io_refillInfo_12_bits_reqID": Field(
                    "io_refillInfo_12_bits_reqID", width=12
                ),
                "io_refillInfo_13_valid": Field(
                    "io_refillInfo_13_valid", width=1
                ),
                "io_refillInfo_13_bits_set": Field(
                    "io_refillInfo_13_bits_set", width=13
                ),
                "io_refillInfo_13_bits_tag": Field(
                    "io_refillInfo_13_bits_tag", width=27
                ),
                "io_refillInfo_13_bits_reqID": Field(
                    "io_refillInfo_13_bits_reqID", width=12
                ),
                "io_refillInfo_14_valid": Field(
                    "io_refillInfo_14_valid", width=1
                ),
                "io_refillInfo_14_bits_set": Field(
                    "io_refillInfo_14_bits_set", width=13
                ),
                "io_refillInfo_14_bits_tag": Field(
                    "io_refillInfo_14_bits_tag", width=27
                ),
                "io_refillInfo_14_bits_reqID": Field(
                    "io_refillInfo_14_bits_reqID", width=12
                ),
                "io_refillInfo_15_valid": Field(
                    "io_refillInfo_15_valid", width=1
                ),
                "io_refillInfo_15_bits_set": Field(
                    "io_refillInfo_15_bits_set", width=13
                ),
                "io_refillInfo_15_bits_tag": Field(
                    "io_refillInfo_15_bits_tag", width=27
                ),
                "io_refillInfo_15_bits_reqID": Field(
                    "io_refillInfo_15_bits_reqID", width=12
                ),
            },
        )
        for pin in self.inputs.values():
            pin.AsImmWrite()
        for name in INPUT_PORT_SPECS:
            self._claim_pin(name)
        for name in OUTPUT_PORT_SPECS:
            self._claim_pin(name)

    @property
    def owned_pins(self) -> frozenset[str]:
        """Every pin bound by this environment (clock is backend-owned)."""
        return frozenset(self._claimed_pins)

    def width_report(self) -> dict[str, int]:
        """Actual width of every bound port plus the clock."""
        report = {"clock": self._bound_widths["clock"]}
        for name in INPUT_PORT_SPECS:
            report[name] = self._bound_widths[name]
        for name in OUTPUT_PORT_SPECS:
            report[name] = self._bound_widths[name]
        return report

    def spec_width_report(self) -> dict[str, int]:
        """Specified width of every port plus the clock (independent of bind)."""
        report = {"clock": CLOCK_PORT_WIDTH}
        report.update(INPUT_PORT_SPECS)
        report.update(OUTPUT_PORT_SPECS)
        return report

    @property
    def cycle(self) -> int:
        """Rising edges crossed since this environment started."""
        return self._cycle

    @property
    def outstanding(self) -> tuple[str, ...]:
        """Response obligations registered but not yet observed."""
        items: list[str] = []
        for (kind, identity), count in sorted(self._obligations.items()):
            items.extend(f"{kind}:{identity}" for _ in range(count))
        return tuple(items)

    def expect_task(self, reqID: int) -> str:
        """Register one expected ``io_task`` response for a buffered reqID."""
        width = TASK_WIDTHS["reqID"]
        if type(reqID) is not int or not 0 <= reqID < (1 << width):
            raise RangeValueError(
                f"expect_task reqID {reqID!r} is not an unsigned {width}-bit integer"
            )
        key = ("task", reqID)
        self._obligations[key] = self._obligations.get(key, 0) + 1
        return f"task:{reqID}"

    def _resolve_obligation(self, kind: str, identity: int) -> tuple[str, ...]:
        key = (kind, identity)
        count = self._obligations.get(key, 0)
        if count <= 0:
            return ()
        if count == 1:
            del self._obligations[key]
        else:
            self._obligations[key] = count - 1
        return (f"{kind}:{identity}",)

    # -- lifecycle ------------------------------------------------------------

    async def __aenter__(self) -> "RefillEnv":
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        await self.close()
        return False

    async def start(self) -> "RefillEnv":
        """Create the single backend/Execution and idle all inputs."""
        if self._started:
            raise RuntimeError("RefillEnv is already started")
        init_clock = getattr(self._dut, "InitClock", None)
        if callable(init_clock):
            init_clock("clock")
        self._backend = XCommClockBackend(self._dut)
        self._execution = Execution(
            self._backend, default_sample=RisingEdge(self._dut.clock)
        )
        await self._execution.__aenter__()
        self._started = True
        self.driver.begin_cycle()
        self.driver.drive({})
        return self

    async def close(self) -> None:
        """Release Execution, then the backend; never calls DUT.Finish()."""
        if not self._started:
            return
        self._started = False
        execution = self._execution
        backend = self._backend
        self._execution = None
        self._backend = None
        try:
            self.driver.begin_cycle()
            self.driver.drive({})
        finally:
            try:
                if execution is not None:
                    await execution.__aexit__(None, None, None)
            finally:
                if backend is not None:
                    backend.close()

    def _require_started(self) -> None:
        if not self._started:
            raise RuntimeError("RefillEnv is not started; use 'async with env'")

    # -- channel validation and encoding --------------------------------------

    def _normalize_alloc(self, alloc: Mapping[str, int]) -> dict[str, int]:
        values = _validate_fields(
            "alloc",
            alloc,
            widths=ALLOC_FIELD_WIDTHS,
            required=ALLOC_REQUIRED_FIELDS,
        )
        return {
            name: values.get(name, 1 if name == "valid" else 0)
            for name in ALLOC_FIELD_ORDER
        }

    def _encode_alloc_normalized(self, normalized: Mapping[str, int]) -> dict[str, int]:
        payload: dict[str, int] = {}
        if normalized["valid"]:
            payload["io_alloc_valid"] = 1
        payload["io_alloc_bits_state_w_snpRsp"] = normalized["state_w_snpRsp"]
        payload["io_alloc_bits_isWrite"] = normalized["isWrite"]
        for field_name in ALLOC_TASK_FIELDS:
            payload[f"io_alloc_bits_task_{field_name}"] = normalized[field_name]
        return payload

    def _normalize_data_response(
        self, kind: str, response: Mapping[str, int]
    ) -> dict[str, int]:
        values = _validate_fields(
            kind,
            response,
            widths=RESP_DATA_FIELD_WIDTHS,
            required=RESP_DATA_REQUIRED_FIELDS,
        )
        return {
            name: values.get(name, 1 if name == "valid" else 0)
            for name in RESP_DATA_FIELD_ORDER
        }

    def _encode_data_response_normalized(
        self, prefix: str, normalized: Mapping[str, int]
    ) -> dict[str, int]:
        payload: dict[str, int] = {}
        if normalized["valid"]:
            payload[f"{prefix}_valid"] = 1
        payload[f"{prefix}_bits_txnID"] = normalized["txnID"]
        payload[f"{prefix}_bits_opcode"] = normalized["opcode"]
        payload[f"{prefix}_bits_resp"] = normalized["resp"]
        payload[f"{prefix}_bits_srcID"] = normalized["srcID"]
        payload[f"{prefix}_bits_dataID"] = normalized["dataID"]
        payload[f"{prefix}_bits_data_data"] = normalized["data"]
        return payload

    def _normalize_resp(self, response: Mapping[str, int]) -> dict[str, int]:
        values = _validate_fields(
            "resp",
            response,
            widths=RESP_FIELD_WIDTHS,
            required=RESP_REQUIRED_FIELDS,
        )
        return {
            name: values.get(name, 1 if name == "valid" else 0)
            for name in RESP_FIELD_ORDER
        }

    def _encode_resp_normalized(self, normalized: Mapping[str, int]) -> dict[str, int]:
        payload: dict[str, int] = {}
        if normalized["valid"]:
            payload["io_resp_valid"] = 1
        payload["io_resp_bits_txnID"] = normalized["txnID"]
        payload["io_resp_bits_opcode"] = normalized["opcode"]
        payload["io_resp_bits_srcID"] = normalized["srcID"]
        return payload

    def _normalize_bypass(
        self, bypass: Mapping[str, Any]
    ) -> dict[str, dict[str, int] | None]:
        if not isinstance(bypass, Mapping):
            raise DriverValueError(
                f"bypass payload must be a mapping, got {type(bypass).__name__}"
            )
        unknown = sorted(set(bypass) - BYPASS_FIELDS)
        if unknown:
            raise UnknownFieldError(f"unknown bypass field(s): {unknown}")
        normalized: dict[str, dict[str, int] | None] = {"ch0": None, "ch1": None}
        present = False
        for channel in ("ch0", "ch1"):
            spec = bypass.get(channel)
            if spec is None:
                continue
            present = True
            if not isinstance(spec, Mapping):
                raise DriverValueError(
                    f"bypass {channel} must be a mapping, got {type(spec).__name__}"
                )
            values = _validate_fields(
                f"bypass.{channel}",
                spec,
                widths=BYPASS_CHANNEL_FIELD_WIDTHS,
                required=BYPASS_CHANNEL_REQUIRED_FIELDS,
            )
            normalized[channel] = {
                name: values.get(name, 1 if name == "valid" else 0)
                for name in BYPASS_CHANNEL_FIELD_ORDER
            }
        if not present:
            raise MissingFieldError(
                "missing required bypass channel: provide ch0 and/or ch1"
            )
        return normalized

    def _encode_bypass_normalized(
        self, normalized: Mapping[str, dict[str, int] | None]
    ) -> dict[str, int]:
        payload: dict[str, int] = {}
        for channel, index in (("ch0", "0"), ("ch1", "1")):
            spec = normalized[channel]
            if spec is None:
                continue
            if spec["valid"]:
                payload[f"io_bypassData_{index}_valid"] = 1
            payload[f"io_bypassData_{index}_bits_txnID"] = spec["txnID"]
            payload[f"io_bypassData_{index}_bits_data_data"] = spec["data"]
        return payload

    def _normalize_read(self, read: Mapping[str, int] | int) -> dict[str, int]:
        if isinstance(read, bool):
            raise RangeValueError(
                f"read id must be an unsigned 4-bit integer, got {read!r}"
            )
        if isinstance(read, int):
            raw: Mapping[str, Any] = {"id": read}
        elif isinstance(read, Mapping):
            raw = read
        else:
            raise DriverValueError(
                f"read payload must be an id integer or a mapping, "
                f"got {type(read).__name__}"
            )
        values = _validate_fields(
            "read",
            raw,
            widths=READ_FIELD_WIDTHS,
            required=READ_REQUIRED_FIELDS,
        )
        return {
            name: values.get(name, 1 if name == "valid" else 0)
            for name in READ_FIELD_ORDER
        }

    def _encode_read_normalized(self, normalized: Mapping[str, int]) -> dict[str, int]:
        payload: dict[str, int] = {}
        if normalized["valid"]:
            payload["io_read_valid"] = 1
        payload["io_read_bits_id"] = normalized["id"]
        return payload

    def _encode_channels(
        self,
        *,
        alloc: Mapping[str, int] | None,
        resp_data: Mapping[str, int] | None,
        resp: Mapping[str, int] | None,
        sn_resp_data: Mapping[str, int] | None,
        bypass: Mapping[str, Any] | None,
        read: Mapping[str, int] | int | None,
        task_ready: int,
        reset: int,
    ) -> tuple[dict[str, int], dict[str, Any], tuple[str, ...]]:
        _validate_level("task_ready", task_ready)
        _validate_level("reset", reset)
        channels: dict[str, dict[str, int]] = {}
        channel_requests: dict[str, Any] = {}
        accepted: list[str] = []
        if reset:
            channels["reset"] = {"reset": 1}
        if task_ready:
            channels["task_ready"] = {"io_task_ready": 1}
        if alloc is not None:
            normalized = self._normalize_alloc(alloc)
            channels["alloc"] = self._encode_alloc_normalized(normalized)
            channel_requests["alloc"] = normalized
            if normalized["valid"]:
                accepted.append("alloc")
        if resp_data is not None:
            normalized = self._normalize_data_response("resp_data", resp_data)
            channels["resp_data"] = self._encode_data_response_normalized(
                "io_respData", normalized
            )
            channel_requests["resp_data"] = normalized
            if normalized["valid"]:
                accepted.append("resp_data")
        if resp is not None:
            normalized = self._normalize_resp(resp)
            channels["resp"] = self._encode_resp_normalized(normalized)
            channel_requests["resp"] = normalized
            if normalized["valid"]:
                accepted.append("resp")
        if sn_resp_data is not None:
            normalized = self._normalize_data_response("sn_resp_data", sn_resp_data)
            channels["sn_resp_data"] = self._encode_data_response_normalized(
                "io_snRespData", normalized
            )
            channel_requests["sn_resp_data"] = normalized
            if normalized["valid"]:
                accepted.append("sn_resp_data")
        if bypass is not None:
            normalized_bypass = self._normalize_bypass(bypass)
            channels["bypass"] = self._encode_bypass_normalized(normalized_bypass)
            channel_requests["bypass"] = normalized_bypass
            for channel in ("ch0", "ch1"):
                spec = normalized_bypass[channel]
                if spec is not None and spec["valid"]:
                    accepted.append(f"bypass.{channel}")
        if read is not None:
            normalized = self._normalize_read(read)
            channels["read"] = self._encode_read_normalized(normalized)
            channel_requests["read"] = normalized
            if normalized["valid"]:
                accepted.append("read")

        flat: dict[str, int] = {}
        for channel, payload in channels.items():
            flat.update(self.driver.claim(channel, payload))
        request: dict[str, Any] = {
            "task_ready": task_ready,
            "reset": reset,
            "channels": channel_requests,
        }
        return flat, request, tuple(accepted)

    # -- clock stepping -------------------------------------------------------

    async def _advance(self, payload: Mapping[str, int]) -> OutputSnapshot:
        self._require_started()
        self.driver.drive(payload)
        await RisingEdge(self._dut.clock)
        self._cycle += 1
        snapshot = self.sample_outputs()
        if self._coverage is not None:
            self._coverage.on_cycle(payload, snapshot)
        self.driver.drive({})
        return snapshot

    async def cycle(self, **pin_overrides: int) -> OutputSnapshot:
        """Self-check helper: drive raw pin values for one cycle and sample."""
        self._require_started()
        self.driver.begin_cycle()
        payload = self.driver.claim("raw", pin_overrides)
        return await self._advance(payload)

    async def send_cycle(
        self,
        *,
        alloc: Mapping[str, int] | None = None,
        resp_data: Mapping[str, int] | None = None,
        resp: Mapping[str, int] | None = None,
        sn_resp_data: Mapping[str, int] | None = None,
        bypass: Mapping[str, Any] | None = None,
        read: Mapping[str, int] | int | None = None,
        task_ready: int = 0,
        reset: int = 0,
    ) -> TransactionResult:
        """Validate, offer all same-cycle channels, cross one edge, sample."""
        self._require_started()
        self.driver.begin_cycle()
        payload, request, accepted_channels = self._encode_channels(
            alloc=alloc,
            resp_data=resp_data,
            resp=resp,
            sn_resp_data=sn_resp_data,
            bypass=bypass,
            read=read,
            task_ready=task_ready,
            reset=reset,
        )
        response = await self._advance(payload)
        return TransactionResult(
            kind="cycle",
            cycle=self.cycle,
            request=request,
            accepted=bool(accepted_channels),
            accepted_channels=accepted_channels,
            reason=(
                "valid channel(s) sampled at rising edge; inputs have no ready"
                if accepted_channels
                else "no valid channel asserted; nothing offered"
            ),
            response=response,
            outstanding=self.outstanding,
        )

    async def step(
        self,
        *,
        alloc: Mapping[str, int] | None = None,
        resp_data: Mapping[str, int] | None = None,
        resp: Mapping[str, int] | None = None,
        sn_resp_data: Mapping[str, int] | None = None,
        bypass: Mapping[str, Any] | None = None,
        read: Mapping[str, int] | int | None = None,
        task_ready: int = 0,
        reset: int = 0,
    ) -> OutputSnapshot:
        """Backward-compatible one-cycle wrapper returning the response snapshot."""
        result = await self.send_cycle(
            alloc=alloc,
            resp_data=resp_data,
            resp=resp,
            sn_resp_data=sn_resp_data,
            bypass=bypass,
            read=read,
            task_ready=task_ready,
            reset=reset,
        )
        return result.response

    async def _send_single(
        self,
        kind: str,
        payload: Mapping[str, int],
        request: Mapping[str, Any],
        accepted_channels: tuple[str, ...],
    ) -> TransactionResult:
        self._require_started()
        self.driver.begin_cycle()
        flat = self.driver.claim(kind, payload)
        response = await self._advance(flat)
        accepted = bool(accepted_channels)
        return TransactionResult(
            kind=kind,
            cycle=self.cycle,
            request=request,
            accepted=accepted,
            accepted_channels=accepted_channels,
            reason=(
                "sampled at rising edge; channel has no ready"
                if accepted
                else "valid deasserted; no request offered"
            ),
            response=response,
            outstanding=self.outstanding,
        )

    # -- public transaction API: request -> accepted -> response -> finish ----

    async def send_alloc(self, **fields: int) -> TransactionResult:
        """Validate and offer one allocation; report request, acceptance, response."""
        normalized = self._normalize_alloc(fields)
        accepted = ("alloc",) if normalized["valid"] else ()
        return await self._send_single(
            "alloc",
            self._encode_alloc_normalized(normalized),
            normalized,
            accepted,
        )

    async def send_resp_data(self, **fields: int) -> TransactionResult:
        """Validate and offer one io_respData beat in the next clock cycle."""
        normalized = self._normalize_data_response("resp_data", fields)
        accepted = ("resp_data",) if normalized["valid"] else ()
        return await self._send_single(
            "resp_data",
            self._encode_data_response_normalized("io_respData", normalized),
            normalized,
            accepted,
        )

    async def send_resp(self, **fields: int) -> TransactionResult:
        """Validate and offer one io_resp (no-data/snoop) response."""
        normalized = self._normalize_resp(fields)
        accepted = ("resp",) if normalized["valid"] else ()
        return await self._send_single(
            "resp",
            self._encode_resp_normalized(normalized),
            normalized,
            accepted,
        )

    async def send_sn_resp_data(self, **fields: int) -> TransactionResult:
        """Validate and offer one io_snRespData beat in the next clock cycle."""
        normalized = self._normalize_data_response("sn_resp_data", fields)
        accepted = ("sn_resp_data",) if normalized["valid"] else ()
        return await self._send_single(
            "sn_resp_data",
            self._encode_data_response_normalized("io_snRespData", normalized),
            normalized,
            accepted,
        )

    async def send_bypass(
        self,
        *,
        ch0: Mapping[str, int] | None = None,
        ch1: Mapping[str, int] | None = None,
    ) -> TransactionResult:
        """Validate and offer the bypass channels in the next clock cycle."""
        normalized = self._normalize_bypass({"ch0": ch0, "ch1": ch1})
        accepted = tuple(
            f"bypass.{channel}"
            for channel in ("ch0", "ch1")
            if normalized[channel] is not None and normalized[channel]["valid"]
        )
        return await self._send_single(
            "bypass",
            self._encode_bypass_normalized(normalized),
            normalized,
            accepted,
        )

    async def send_read(self, id: int | Mapping[str, int]) -> TransactionResult:
        """Validate and issue one io_read for a 4-bit buffer index."""
        normalized = self._normalize_read(id)
        accepted = ("read",) if normalized["valid"] else ()
        return await self._send_single(
            "read",
            self._encode_read_normalized(normalized),
            normalized,
            accepted,
        )

    # Backward-compatible convenience wrappers returning only the snapshot.
    async def alloc(self, **fields: int) -> OutputSnapshot:
        """Offer one allocation transaction in the next clock cycle."""
        return (await self.send_alloc(**fields)).response

    async def resp_data(self, **fields: int) -> OutputSnapshot:
        """Offer one io_respData beat in the next clock cycle."""
        return (await self.send_resp_data(**fields)).response

    async def resp(self, **fields: int) -> OutputSnapshot:
        """Offer one io_resp (no-data/snoop) response in the next cycle."""
        return (await self.send_resp(**fields)).response

    async def sn_resp_data(self, **fields: int) -> OutputSnapshot:
        """Offer one io_snRespData beat in the next clock cycle."""
        return (await self.send_sn_resp_data(**fields)).response

    async def bypass(
        self,
        *,
        ch0: Mapping[str, int] | None = None,
        ch1: Mapping[str, int] | None = None,
    ) -> OutputSnapshot:
        """Offer the bypass channels in the next clock cycle."""
        return (await self.send_bypass(ch0=ch0, ch1=ch1)).response

    async def read(self, id: int | Mapping[str, int]) -> OutputSnapshot:
        """Issue one io_read for 4-bit buffer id in the next clock cycle."""
        return (await self.send_read(id)).response

    async def idle(self, cycles: int = 1, *, task_ready: int = 0) -> OutputSnapshot:
        """Advance ``cycles`` cycles with no channel events."""
        _validate_count("cycles", cycles)
        _validate_level("task_ready", task_ready)
        snapshot: OutputSnapshot | None = None
        for _ in range(cycles):
            snapshot = await self.step(task_ready=task_ready)
        if snapshot is None:
            snapshot = self.sample_outputs()
        return snapshot

    async def reset(
        self,
        *,
        hold_cycles: int = 2,
        probe: Mapping[str, int] | None = None,
    ) -> ResetObservation:
        """Assert reset between edges, hold it, then release it.

        ``probe`` (optional raw pin values) is driven while reset is held so a
        test can confirm that held reset suppresses input writes.
        """
        self._require_started()
        _validate_count("hold_cycles", hold_cycles)
        self.driver.begin_cycle()
        self.driver.claim("reset", {"reset": 1})
        self.driver.drive({"reset": 1})
        await CombStable()
        immediate = self.sample_outputs()
        if self._coverage is not None:
            self._coverage.on_reset_immediate(immediate)

        held: list[OutputSnapshot] = []
        for _ in range(hold_cycles):
            self.driver.begin_cycle()
            values = dict(self.driver.claim("reset", {"reset": 1}))
            if probe:
                values.update(self.driver.claim("probe", probe))
            self.driver.drive(values)
            await RisingEdge(self._dut.clock)
            self._cycle += 1
            held_snapshot = self.sample_outputs()
            if self._coverage is not None:
                self._coverage.on_reset_hold(held_snapshot)
            held.append(held_snapshot)

        self.driver.begin_cycle()
        self.driver.claim("reset", {"reset": 0})
        self.driver.drive({"reset": 0})
        await CombStable()
        released = self.sample_outputs()
        if self._coverage is not None:
            self._coverage.on_reset_release(released)
        return ResetObservation(
            immediate=immediate, held=tuple(held), released=released
        )

    async def wait_task(
        self,
        *,
        accept: bool = True,
        timeout_cycles: int = 20,
    ) -> TaskResponse:
        """Wait for the first offered ``io_task`` response within a bounded budget.

        The first ``io_task_valid`` observed is returned without waiting for any
        particular value.  When ``accept`` is true the offered task is
        handshaken with ``io_task_ready=1`` on the next rising edge; otherwise
        the response is only observed and the caller may accept it later.
        """
        self._require_started()
        if type(accept) is not bool:
            raise RangeValueError(f"accept must be a bool, got {accept!r}")
        _validate_count("timeout_cycles", timeout_cycles)
        offered = self.sample_outputs()
        waited = 0
        while offered.task_valid == 0 and waited < timeout_cycles:
            offered = await self.step(task_ready=0)
            waited += 1
        if offered.task_valid == 0:
            raise ResponseTimeoutError(
                f"no io_task_valid observed within {timeout_cycles} cycles "
                f"(cycle {self.cycle})"
            )
        self._tasks_observed += 1
        observed_cycle = self.cycle
        resolved = self._resolve_obligation("task", offered.task["reqID"])
        if not accept:
            return TaskResponse(
                cycle=observed_cycle,
                valid=1,
                ready=0,
                accepted=False,
                task=dict(offered.task),
                data0=offered.data0,
                data1=offered.data1,
                widths=dict(offered.widths),
                offered=offered,
                after=offered,
                resolved_obligations=resolved,
            )
        after = await self.step(task_ready=1)
        self._tasks_accepted += 1
        return TaskResponse(
            cycle=observed_cycle,
            valid=1,
            ready=1,
            accepted=True,
            task=dict(offered.task),
            data0=offered.data0,
            data1=offered.data1,
            widths=dict(offered.widths),
            offered=offered,
            after=after,
            resolved_obligations=resolved,
        )

    async def finish(
        self,
        *,
        observe_cycles: int = 0,
        require_no_task: bool = False,
    ) -> FinishReport:
        """End-of-transaction settlement check (never fabricates responses).

        Advances ``observe_cycles`` idle cycles, then verifies every expected
        response obligation was observed and (optionally) that no ``io_task``
        response remains offered.  The environment lifecycle stays with the
        fixture; this is the transaction-level finish gate.
        """
        self._require_started()
        _validate_count("observe_cycles", observe_cycles)
        if type(require_no_task) is not bool:
            raise RangeValueError(
                f"require_no_task must be a bool, got {require_no_task!r}"
            )
        observations: list[OutputSnapshot] = []
        for _ in range(observe_cycles):
            observations.append(await self.idle(1, task_ready=0))
        current = self.sample_outputs()
        if self._obligations:
            raise OutstandingTransactionError(
                f"unresolved transaction obligations at finish: "
                f"{list(self.outstanding)}"
            )
        if require_no_task:
            for snapshot in (*observations, current):
                if snapshot.task_valid:
                    raise UnexpectedResponseError(
                        f"io_task_valid still asserted during finish at cycle "
                        f"{self.cycle}: bufID={snapshot.task.get('bufID')} "
                        f"reqID={snapshot.task.get('reqID')}"
                    )
        return FinishReport(
            finished=True,
            cycle=self.cycle,
            observations=tuple(observations),
            current=current,
            outstanding=self.outstanding,
            task_responses_observed=self._tasks_observed,
            task_responses_accepted=self._tasks_accepted,
        )

    # -- output sampling ------------------------------------------------------

    def _note_width(self, name: str, actual: int) -> None:
        expected = OUTPUT_PORT_SPECS[name]
        bound = self._bound_widths[name]
        if actual != bound:
            self.width_issues.append((name, bound, actual))
        if actual != expected and (name, expected, actual) not in self.width_issues:
            self.width_issues.append((name, expected, actual))

    def sample_outputs(self) -> OutputSnapshot:
        """Sample every output channel once into an immutable snapshot."""
        raw = self.outputs.sample()
        task: dict[str, int] = {}
        widths: dict[str, int] = {}
        for field_name in TASK_FIELDS:
            name = f"io_task_bits_{field_name}"
            value = raw[name]
            self._note_width(name, value.width)
            task[field_name] = value.as_int()
            widths[f"task.{field_name}"] = value.width

        task_valid_value = raw["io_task_valid"]
        self._note_width("io_task_valid", task_valid_value.width)
        task_valid = task_valid_value.as_int()
        widths["task_valid"] = task_valid_value.width

        data0_value = raw["io_data_data_0_data"]
        self._note_width("io_data_data_0_data", data0_value.width)
        data0 = data0_value.as_int()
        widths["data0"] = data0_value.width
        data1_value = raw["io_data_data_1_data"]
        self._note_width("io_data_data_1_data", data1_value.width)
        data1 = data1_value.as_int()
        widths["data1"] = data1_value.width

        refill: list[RefillInfo] = []
        for index in range(16):
            fields: dict[str, int] = {}
            for suffix in ("valid", "bits_set", "bits_tag", "bits_reqID"):
                name = f"io_refillInfo_{index}_{suffix}"
                value = raw[name]
                self._note_width(name, value.width)
                fields[suffix] = value.as_int()
                logical = suffix.removeprefix("bits_")
                widths[f"refill.{index}.{logical}"] = value.width
            refill.append(
                RefillInfo(
                    valid=fields["valid"],
                    set=fields["bits_set"],
                    tag=fields["bits_tag"],
                    reqID=fields["bits_reqID"],
                )
            )

        return OutputSnapshot(
            task_valid=task_valid,
            task=task,
            data0=data0,
            data1=data1,
            refill=tuple(refill),
            widths=widths,
        )

    # -- comparison chain -----------------------------------------------------

    def compare(self, expected: Any, actual: Any, *, name: str = "refill.env") -> None:
        """Compare one known-answer sample through Toffee Scoreboard."""
        Scoreboard(name).check(expected=expected, actual=actual)

    def check_ut(
        self, matrix_id: str, *, expected: Any, actual: Any
    ) -> None:
        """Compare a matrix cell through the RunToffee ``ut_check`` fixture."""
        if self._ut_check is None:
            raise RuntimeError("ut_check fixture is not bound to this environment")
        self._ut_check(matrix_id, expected=expected, actual=actual)
