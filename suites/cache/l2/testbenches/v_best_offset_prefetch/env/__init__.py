"""Port binding and transaction environment for ``v_best_offset_prefetch``.

The port names and widths in this module are checked against the staged RTL
interface.  Functional semantics remain inferred/open in the design and
verification specifications; this module only owns physical-port binding,
drive/sample direction, width checks, and immutable snapshots.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, ClassVar, Mapping

from toffee import Bundle, FallingEdge, Field, RisingEdge, Scoreboard

from suites.cache.l2.testbenches.v_best_offset_prefetch.model import IndependentPrefetchOracle


class PortBindingError(ValueError):
    """Raised when a caller violates the bound port or transaction contract."""


class TransactionPhase(str, Enum):
    """Host-side phases kept distinct from one another by the public API."""

    TRAINING_OFFERED = "training_offered"
    TRAINING_ACCEPTED = "training_accepted"
    TLB_REQUEST_EMITTED = "tlb_request_emitted"
    OUTPUT_DELIVERED = "output_delivered"
    RUN_ENDED = "run_ended"


def _validate_bits(
    name: str,
    value: Any,
    width: int,
    *,
    label: str = "input",
) -> None:
    """Require an exact integer value that fits the specified bit width."""

    if type(value) is not int:
        raise PortBindingError(
            f"{label} {name!r} requires an int, got {type(value).__name__}"
        )
    if not 0 <= value < (1 << width):
        raise PortBindingError(
            f"{label} {name!r}={value!r} does not fit {width} bit(s)"
        )


def _validate_mapping_fields(
    values: Mapping[str, int],
    widths: Mapping[str, int],
    *,
    label: str,
) -> dict[str, int]:
    """Require every named field exactly once and reject unknown or omitted keys."""

    if not isinstance(values, Mapping):
        raise PortBindingError(f"{label} must be supplied as a mapping")
    supplied = set(values)
    unknown = supplied - set(widths)
    if unknown:
        raise PortBindingError(f"unknown {label} field(s): {sorted(unknown)}")
    missing = set(widths) - supplied
    if missing:
        raise PortBindingError(f"missing {label} field(s): {sorted(missing)}")
    normalized: dict[str, int] = {}
    for name, width in widths.items():
        value = values[name]
        _validate_bits(name, value, width, label=label)
        normalized[name] = value
    return normalized


INPUT_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        # Clock, reset, and top-level controls.
        "clock": 1,
        "reset": 1,
        "io_enable": 1,
        "io_pfCtrlOfDelayLatency": 10,
        "io_fdbkDegree": 2,
        # Training request channel.
        "io_train_valid": 1,
        "io_train_bits_tag": 32,
        "io_train_bits_set": 10,
        "io_train_bits_needT": 1,
        "io_train_bits_source": 8,
        "io_train_bits_vaddr": 44,
        # TLB/PMP response inputs (no request ID or PMP valid).
        "io_tlb_req_resp_valid": 1,
        "io_tlb_req_resp_bits_paddr_0": 48,
        "io_tlb_req_resp_bits_pbmt": 2,
        "io_tlb_req_resp_bits_miss": 1,
        "io_tlb_req_resp_bits_excp_0_gpf_ld": 1,
        "io_tlb_req_resp_bits_excp_0_pf_ld": 1,
        "io_tlb_req_resp_bits_excp_0_af_ld": 1,
        "io_tlb_req_pmp_resp_ld": 1,
        "io_tlb_req_pmp_resp_mmio": 1,
        # Downstream prefetch output backpressure.
        "io_req_ready": 1,
        # 256x13 bore variable MBIST interface.
        "boreChildrenBd_bore_addr": 9,
        "boreChildrenBd_bore_addr_rd": 9,
        "boreChildrenBd_bore_wdata": 13,
        "boreChildrenBd_bore_wmask": 1,
        "boreChildrenBd_bore_re": 1,
        "boreChildrenBd_bore_we": 1,
        "boreChildrenBd_bore_ack": 1,
        "boreChildrenBd_bore_selectedOH": 1,
        "boreChildrenBd_bore_array": 4,
        # Four 64x64 bore_1..bore_4 variable MBIST interfaces.
        "boreChildrenBd_bore_1_addr": 7,
        "boreChildrenBd_bore_1_addr_rd": 7,
        "boreChildrenBd_bore_1_wdata": 64,
        "boreChildrenBd_bore_1_wmask": 64,
        "boreChildrenBd_bore_1_re": 1,
        "boreChildrenBd_bore_1_we": 1,
        "boreChildrenBd_bore_1_ack": 1,
        "boreChildrenBd_bore_1_selectedOH": 1,
        "boreChildrenBd_bore_1_array": 4,
        "boreChildrenBd_bore_2_addr": 7,
        "boreChildrenBd_bore_2_addr_rd": 7,
        "boreChildrenBd_bore_2_wdata": 64,
        "boreChildrenBd_bore_2_wmask": 64,
        "boreChildrenBd_bore_2_re": 1,
        "boreChildrenBd_bore_2_we": 1,
        "boreChildrenBd_bore_2_ack": 1,
        "boreChildrenBd_bore_2_selectedOH": 1,
        "boreChildrenBd_bore_2_array": 4,
        "boreChildrenBd_bore_3_addr": 7,
        "boreChildrenBd_bore_3_addr_rd": 7,
        "boreChildrenBd_bore_3_wdata": 64,
        "boreChildrenBd_bore_3_wmask": 64,
        "boreChildrenBd_bore_3_re": 1,
        "boreChildrenBd_bore_3_we": 1,
        "boreChildrenBd_bore_3_ack": 1,
        "boreChildrenBd_bore_3_selectedOH": 1,
        "boreChildrenBd_bore_3_array": 4,
        "boreChildrenBd_bore_4_addr": 7,
        "boreChildrenBd_bore_4_addr_rd": 7,
        "boreChildrenBd_bore_4_wdata": 64,
        "boreChildrenBd_bore_4_wmask": 64,
        "boreChildrenBd_bore_4_re": 1,
        "boreChildrenBd_bore_4_we": 1,
        "boreChildrenBd_bore_4_ack": 1,
        "boreChildrenBd_bore_4_selectedOH": 1,
        "boreChildrenBd_bore_4_array": 4,
        # Five SRAM wrapper shared-control groups.
        "sigFromSrams_bore_ram_hold": 1,
        "sigFromSrams_bore_ram_bypass": 1,
        "sigFromSrams_bore_ram_bp_clken": 1,
        "sigFromSrams_bore_ram_aux_clk": 1,
        "sigFromSrams_bore_ram_aux_ckbp": 1,
        "sigFromSrams_bore_ram_mcp_hold": 1,
        "sigFromSrams_bore_cgen": 1,
        "sigFromSrams_bore_1_ram_hold": 1,
        "sigFromSrams_bore_1_ram_bypass": 1,
        "sigFromSrams_bore_1_ram_bp_clken": 1,
        "sigFromSrams_bore_1_ram_aux_clk": 1,
        "sigFromSrams_bore_1_ram_aux_ckbp": 1,
        "sigFromSrams_bore_1_ram_mcp_hold": 1,
        "sigFromSrams_bore_1_cgen": 1,
        "sigFromSrams_bore_2_ram_hold": 1,
        "sigFromSrams_bore_2_ram_bypass": 1,
        "sigFromSrams_bore_2_ram_bp_clken": 1,
        "sigFromSrams_bore_2_ram_aux_clk": 1,
        "sigFromSrams_bore_2_ram_aux_ckbp": 1,
        "sigFromSrams_bore_2_ram_mcp_hold": 1,
        "sigFromSrams_bore_2_cgen": 1,
        "sigFromSrams_bore_3_ram_hold": 1,
        "sigFromSrams_bore_3_ram_bypass": 1,
        "sigFromSrams_bore_3_ram_bp_clken": 1,
        "sigFromSrams_bore_3_ram_aux_clk": 1,
        "sigFromSrams_bore_3_ram_aux_ckbp": 1,
        "sigFromSrams_bore_3_ram_mcp_hold": 1,
        "sigFromSrams_bore_3_cgen": 1,
        "sigFromSrams_bore_4_ram_hold": 1,
        "sigFromSrams_bore_4_ram_bypass": 1,
        "sigFromSrams_bore_4_ram_bp_clken": 1,
        "sigFromSrams_bore_4_ram_aux_clk": 1,
        "sigFromSrams_bore_4_ram_aux_ckbp": 1,
        "sigFromSrams_bore_4_ram_mcp_hold": 1,
        "sigFromSrams_bore_4_cgen": 1,
    }
)


CLOCK_PORT = "clock"
DRIVEN_INPUT_WIDTHS: Mapping[str, int] = MappingProxyType(
    {name: width for name, width in INPUT_WIDTHS.items() if name != CLOCK_PORT}
)


OUTPUT_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "io_train_ready": 1,
        "io_tlb_req_req_valid": 1,
        "io_tlb_req_req_bits_vaddr": 50,
        "io_req_valid": 1,
        "io_req_bits_tag": 32,
        "io_req_bits_set": 10,
        "io_req_bits_vaddr": 44,
        "io_req_bits_needT": 1,
        "io_req_bits_source": 8,
        "io_req_bits_cdpPfDepth": 2,
        "boreChildrenBd_bore_rdata": 13,
        "boreChildrenBd_bore_1_rdata": 64,
        "boreChildrenBd_bore_2_rdata": 64,
        "boreChildrenBd_bore_3_rdata": 64,
        "boreChildrenBd_bore_4_rdata": 64,
    }
)


OUTPUT_PAYLOAD_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "io_req_bits_tag": OUTPUT_WIDTHS["io_req_bits_tag"],
        "io_req_bits_set": OUTPUT_WIDTHS["io_req_bits_set"],
        "io_req_bits_vaddr": OUTPUT_WIDTHS["io_req_bits_vaddr"],
        "io_req_bits_needT": OUTPUT_WIDTHS["io_req_bits_needT"],
        "io_req_bits_source": OUTPUT_WIDTHS["io_req_bits_source"],
        "io_req_bits_cdpPfDepth": OUTPUT_WIDTHS["io_req_bits_cdpPfDepth"],
    }
)


def validate_expected_output(values: Mapping[str, int]) -> dict[str, int]:
    """Validate an independent expected response at specification precision."""

    return _validate_mapping_fields(
        values,
        OUTPUT_PAYLOAD_WIDTHS,
        label="expected output",
    )


def _schema(widths: Mapping[str, int]) -> dict[str, Field]:
    """Create strict field descriptors; absent ports fail during binding."""

    return {name: Field(name, width=width) for name, width in widths.items()}


@dataclass(frozen=True)
class PortSnapshot:
    """Immutable outputs captured at one contract sampling point."""

    values: Mapping[str, Any]

    def __getitem__(self, name: str) -> Any:
        return self.values[name]

    def as_ints(self) -> dict[str, int]:
        """Decode every captured output explicitly; X/Z raises from Toffee."""

        return {name: value.as_int() for name, value in self.values.items()}

    def widths(
        self,
        names: tuple[str, ...] | None = None,
    ) -> dict[str, int]:
        """Return the actual sampled width metadata without coercing values."""

        selected = tuple(self.values) if names is None else names
        result: dict[str, int] = {}
        for name in selected:
            if name not in self.values:
                raise PortBindingError(f"sampled snapshot has no output {name!r}")
            width = getattr(self.values[name], "width", None)
            if type(width) is not int:
                raise PortBindingError(
                    f"sampled output {name!r} has invalid width metadata"
                )
            result[name] = width
        return result


class VBestOffsetPrefetchPorts:
    """The sole owner of physical input driving and output sampling.

    Tests and higher-level agents must use this wrapper rather than accessing
    ``raw_dut`` or physical pins directly.  The wrapper separates input and
    output schemas, validates complete drives without default-zero filling,
    and returns immutable snapshots for later checking and coverage sampling.
    """

    def __init__(self, dut: Any):
        self.inputs = Bundle.bind(
            dut, _schema(DRIVEN_INPUT_WIDTHS), path="inputs"
        )
        self.clock = Bundle.bind(
            dut,
            {CLOCK_PORT: Field(CLOCK_PORT, width=INPUT_WIDTHS[CLOCK_PORT])},
            path="clock",
        )
        self.outputs = Bundle.bind(dut, _schema(OUTPUT_WIDTHS), path="outputs")
        self._input_names = frozenset(DRIVEN_INPUT_WIDTHS)
        self._output_names = frozenset(OUTPUT_WIDTHS)
        self._driven_once = False

    def validate(self, values: Mapping[str, int]) -> None:
        """Validate one complete non-clock input vector without touching DUT."""

        if not isinstance(values, Mapping):
            raise PortBindingError("input drive values must be a mapping")
        supplied = set(values)
        if CLOCK_PORT in supplied:
            raise PortBindingError(
                "clock is owned by XCommClockBackend and cannot be driven here"
            )
        unknown = supplied - self._input_names
        if unknown:
            raise PortBindingError(f"unknown input port(s): {sorted(unknown)}")
        if supplied != self._input_names:
            missing = sorted(self._input_names - supplied)
            raise PortBindingError(
                "complete non-clock input vector required; missing "
                f"{missing}"
            )
        for name, value in values.items():
            if type(value) is not int:
                raise PortBindingError(
                    f"input {name!r} requires an int, got {type(value).__name__}"
                )
            width = DRIVEN_INPUT_WIDTHS[name]
            if not 0 <= value < (1 << width):
                raise PortBindingError(
                    f"input {name!r}={value!r} does not fit {width} bit(s)"
                )

    def drive(self, values: Mapping[str, int]) -> None:
        """Drive one complete non-clock input vector; never fill omissions.

        ``clock`` is reserved for ``XCommClockBackend`` and is rejected here.
        Bundle.drive validates the recursive shape before the first write, so
        omitted and unknown ports fail at this boundary.
        """

        self.validate(values)
        self.inputs.drive(dict(values))
        self._driven_once = True

    def drive_all(self, values: Mapping[str, int]) -> None:
        """Replace the complete non-clock input vector in one transaction."""

        self.drive(values)

    def sample(self) -> PortSnapshot:
        """Capture all output ports together as one immutable snapshot."""

        captured = self.outputs.sample()
        return PortSnapshot(
            MappingProxyType(
                {name: captured[name] for name in OUTPUT_WIDTHS}
            )
        )

    def widths(self) -> tuple[dict[str, int], dict[str, int]]:
        """Read the actual exported widths without using them as spec truth."""

        input_sample = self.inputs.sample()
        clock_sample = self.clock.sample()
        output_sample = self.sample()
        actual_inputs = {
            name: input_sample[name].width for name in DRIVEN_INPUT_WIDTHS
        }
        actual_inputs[CLOCK_PORT] = clock_sample[CLOCK_PORT].width
        actual_outputs = {
            name: value.width for name, value in output_sample.values.items()
        }
        return actual_inputs, actual_outputs

    def check_widths(self, ut_check: Any) -> None:
        """Compare exported widths with the independent staged-RTL port list."""

        actual_inputs, actual_outputs = self.widths()
        ut_check(
            "M-PORT-WIDTH-INPUT",
            expected=dict(INPUT_WIDTHS),
            actual=actual_inputs,
        )
        ut_check(
            "M-PORT-WIDTH-OUTPUT",
            expected=dict(OUTPUT_WIDTHS),
            actual=actual_outputs,
        )


class VBestOffsetPrefetchDriver:
    """Sole writer for every non-clock DUT input.

    The protocol needs one atomic complete-vector replacement on a falling
    edge. A protocol-specific driver keeps that ownership explicit instead of
    spreading one hundred physical signal claims across tests or scheduling
    several independent drivers with no shared transaction boundary.
    """

    def __init__(self, ports: VBestOffsetPrefetchPorts, clock: Any):
        self.ports = ports
        self.clock = clock
        self._closed = False
        self._write_count = 0

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def write_count(self) -> int:
        return self._write_count

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("v_best_offset_prefetch driver is closed")

    async def __aenter__(self) -> VBestOffsetPrefetchDriver:
        self._require_open()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self.close()
        return False

    def drive_now(self, values: Mapping[str, int]) -> None:
        """Replace the complete non-clock vector without advancing time."""

        self._require_open()
        self.ports.drive_all(values)
        self._write_count += 1

    async def drive_at_falling(self, values: Mapping[str, int]) -> None:
        """Present one complete vector before the next rising sampling edge."""

        self._require_open()
        await FallingEdge(self.clock)
        self.drive_now(values)

    def close(self) -> None:
        """Release the driver's logical ownership on every shutdown path."""

        self._closed = True


class VBestOffsetPrefetchMonitor:
    """Sole producer of immutable rising-edge snapshots for this environment.

    Training acceptance, TLB emission, and output delivery can occur on the
    same edge and must be captured together before any ledger update. This
    protocol-specific monitor keeps that atomic snapshot on one consumption
    path; it never writes DUT pins.
    """

    def __init__(self, ports: VBestOffsetPrefetchPorts, clock: Any):
        self.ports = ports
        self.clock = clock
        self._execution: Any | None = None
        self._closed = False
        self._started = False
        self._sample_count = 0

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def started(self) -> bool:
        return self._started

    @property
    def sample_count(self) -> int:
        return self._sample_count

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("v_best_offset_prefetch monitor is closed")

    def start(self, execution: Any) -> None:
        """Bind to the owning Execution without adding a second consumer."""

        self._require_open()
        if self._started:
            raise RuntimeError("v_best_offset_prefetch monitor already started")
        if execution is None:
            raise PortBindingError("monitor requires a non-null Execution")
        self._execution = execution
        self._started = True

    async def aclose(self) -> None:
        """Release monitor ownership when Execution exits on any path."""

        self.close()

    async def next_rising(self) -> PortSnapshot:
        """Wait for the contract sampling edge and capture every output."""

        self._require_open()
        await RisingEdge(self.clock)
        snapshot = self.ports.sample()
        self._sample_count += 1
        return snapshot

    def close(self) -> None:
        """Release monitor ownership on normal and exceptional teardown."""

        self._closed = True


TRAINING_REQUEST_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "tag": INPUT_WIDTHS["io_train_bits_tag"],
        "set_index": INPUT_WIDTHS["io_train_bits_set"],
        "need_t": INPUT_WIDTHS["io_train_bits_needT"],
        "source": INPUT_WIDTHS["io_train_bits_source"],
        "vaddr": INPUT_WIDTHS["io_train_bits_vaddr"],
    }
)

TLB_RESPONSE_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "paddr": INPUT_WIDTHS["io_tlb_req_resp_bits_paddr_0"],
        "pbmt": INPUT_WIDTHS["io_tlb_req_resp_bits_pbmt"],
        "miss": INPUT_WIDTHS["io_tlb_req_resp_bits_miss"],
        "gpf_ld": INPUT_WIDTHS["io_tlb_req_resp_bits_excp_0_gpf_ld"],
        "pf_ld": INPUT_WIDTHS["io_tlb_req_resp_bits_excp_0_pf_ld"],
        "af_ld": INPUT_WIDTHS["io_tlb_req_resp_bits_excp_0_af_ld"],
        "pmp_ld": INPUT_WIDTHS["io_tlb_req_pmp_resp_ld"],
        "pmp_mmio": INPUT_WIDTHS["io_tlb_req_pmp_resp_mmio"],
    }
)

_MISSING = object()


@dataclass(frozen=True)
class TrainingRequest:
    """One range-checked training transaction payload."""

    tag: int
    set_index: int
    need_t: int
    source: int
    vaddr: int

    def __post_init__(self) -> None:
        for name, width in TRAINING_REQUEST_WIDTHS.items():
            _validate_bits(
                name,
                getattr(self, name),
                width,
                label="training request",
            )

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> TrainingRequest:
        """Build from an exact mapping, rejecting omitted and unknown fields."""

        fields = _validate_mapping_fields(
            values,
            TRAINING_REQUEST_WIDTHS,
            label="training request",
        )
        return cls(**fields)

    def as_inputs(self) -> dict[str, int]:
        return {
            "io_train_bits_tag": self.tag,
            "io_train_bits_set": self.set_index,
            "io_train_bits_needT": self.need_t,
            "io_train_bits_source": self.source,
            "io_train_bits_vaddr": self.vaddr,
        }


@dataclass(frozen=True)
class TlbResponse:
    """One complete TLB/PMP response, with no implicit zero-filled fields."""

    paddr: int
    pbmt: int
    miss: int
    gpf_ld: int
    pf_ld: int
    af_ld: int
    pmp_ld: int
    pmp_mmio: int

    def __post_init__(self) -> None:
        for name, width in TLB_RESPONSE_WIDTHS.items():
            _validate_bits(
                name,
                getattr(self, name),
                width,
                label="TLB response",
            )

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> TlbResponse:
        """Build from an exact mapping, rejecting omitted and unknown fields."""

        fields = _validate_mapping_fields(
            values,
            TLB_RESPONSE_WIDTHS,
            label="TLB response",
        )
        return cls(**fields)

    def as_inputs(self) -> dict[str, int]:
        return {
            "io_tlb_req_resp_valid": 1,
            "io_tlb_req_resp_bits_paddr_0": self.paddr,
            "io_tlb_req_resp_bits_pbmt": self.pbmt,
            "io_tlb_req_resp_bits_miss": self.miss,
            "io_tlb_req_resp_bits_excp_0_gpf_ld": self.gpf_ld,
            "io_tlb_req_resp_bits_excp_0_pf_ld": self.pf_ld,
            "io_tlb_req_resp_bits_excp_0_af_ld": self.af_ld,
            "io_tlb_req_pmp_resp_ld": self.pmp_ld,
            "io_tlb_req_pmp_resp_mmio": self.pmp_mmio,
        }


@dataclass(frozen=True)
class TrainingOffer:
    """An offer presented to the DUT; acceptance is a separate event."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.TRAINING_OFFERED
    epoch: int
    cycle: int
    request: TrainingRequest


@dataclass(frozen=True)
class TrainingAcceptance:
    """A real ``io_train_valid && io_train_ready`` rising-edge handshake."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.TRAINING_ACCEPTED
    epoch: int
    cycle: int
    request: TrainingRequest
    snapshot: PortSnapshot


@dataclass(frozen=True)
class TrainingRejection:
    """A held training offer sampled on an ``io_train_ready == 0`` edge."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.TRAINING_OFFERED
    epoch: int
    cycle: int
    request: TrainingRequest
    snapshot: PortSnapshot


@dataclass(frozen=True)
class TlbRequest:
    """A real, ready-less TLB request emitted on one rising edge."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.TLB_REQUEST_EMITTED
    epoch: int
    cycle: int
    vaddr: int
    snapshot: PortSnapshot


@dataclass(frozen=True)
class OutputDelivery:
    """A real output response plus the widths sampled on its handshake edge."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.OUTPUT_DELIVERED
    epoch: int
    cycle: int
    payload: Mapping[str, int]
    snapshot: PortSnapshot
    sampled_widths: Mapping[str, int] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.payload, Mapping):
            raise PortBindingError("output response payload must be a mapping")
        widths = (
            self.snapshot.widths()
            if self.sampled_widths is None
            else dict(self.sampled_widths)
        )
        for name, width in widths.items():
            if type(name) is not str or type(width) is not int:
                raise PortBindingError(
                    "sampled response widths require string names and int widths"
                )
        object.__setattr__(self, "sampled_widths", MappingProxyType(widths))


@dataclass(frozen=True)
class EnvironmentSummary:
    """Bounded end check; it never manufactures missing responses."""

    phase: ClassVar[TransactionPhase] = TransactionPhase.RUN_ENDED
    cycles: int
    trainings_offered: int
    trainings_accepted: int
    tlb_requests_seen: int
    outputs_delivered: int
    reset_count: int
    last_snapshot: PortSnapshot | None


def idle_inputs() -> dict[str, int]:
    """Return a complete explicit idle vector for every non-clock input.

    The complete key set comes from the staged port list, so a newly added
    exported input cannot silently retain an implicit zero.  Configuration
    values are the RTL defaults used for deterministic characterization; tests
    override them explicitly when exercising non-default behavior.
    """

    values = {name: 0 for name in DRIVEN_INPUT_WIDTHS}
    values.update(
        {
            "io_enable": 0,
            "io_pfCtrlOfDelayLatency": 10,
            "io_fdbkDegree": 2,
            "io_req_ready": 0,
        }
    )
    return values


class VBestOffsetPrefetchEnv:
    """Transaction environment bound to the real Picker DUT.

    One root fixture owns the active ``Execution`` and ``XCommClockBackend``.
    This class never calls ``dut.Step`` or ``dut.RefreshComb``; all temporal
    progress is requested through Toffee triggers.  Each rising edge captures
    every output channel before updating training, TLB-request, and output
    delivery ledgers.
    """

    def __init__(
        self,
        dut: Any,
        ut_check: Any,
        *,
        ports: VBestOffsetPrefetchPorts | None = None,
        driver: VBestOffsetPrefetchDriver | None = None,
        monitor: VBestOffsetPrefetchMonitor | None = None,
    ):
        self.ports = ports if ports is not None else VBestOffsetPrefetchPorts(dut)
        self.clock = dut.clock
        self.driver = (
            driver
            if driver is not None
            else VBestOffsetPrefetchDriver(self.ports, self.clock)
        )
        self.monitor = (
            monitor
            if monitor is not None
            else VBestOffsetPrefetchMonitor(self.ports, self.clock)
        )
        self.check = ut_check
        self._alignment_scoreboard = Scoreboard(
            "v_best_offset_prefetch.tlb_request_page_alignment"
        )
        self.reference_model = IndependentPrefetchOracle()
        self._inputs = idle_inputs()
        self._driven_once = False
        self._epoch = 0
        self._cycle = 0
        self._reset_count = 0
        self._last_snapshot: PortSnapshot | None = None
        self.trainings_offered: list[TrainingOffer] = []
        self.trainings: list[TrainingAcceptance] = []
        self.training_rejections: list[TrainingRejection] = []
        self.tlb_requests: list[TlbRequest] = []
        self.outputs: list[OutputDelivery] = []
        self._output_cursor = 0

    @property
    def cycle(self) -> int:
        return self._cycle

    @property
    def epoch(self) -> int:
        return self._epoch

    @property
    def last_snapshot(self) -> PortSnapshot:
        if self._last_snapshot is None:
            raise RuntimeError("no sampled DUT edge yet")
        return self._last_snapshot

    @staticmethod
    def _known_int(snapshot: PortSnapshot, name: str) -> int:
        try:
            return snapshot[name].as_int()
        except Exception as exc:
            raise PortBindingError(
                f"output {name!r} is unknown (X/Z) at sampled rising edge"
            ) from exc

    def _record_edge(self, snapshot: PortSnapshot) -> None:
        """Sample all channels first, then update ledgers for this edge."""

        train_ready = self._known_int(snapshot, "io_train_ready")
        tlb_request_valid = self._known_int(
            snapshot, "io_tlb_req_req_valid"
        )
        output_valid = self._known_int(snapshot, "io_req_valid")

        if self._inputs["io_train_valid"]:
            request = TrainingRequest(
                tag=self._inputs["io_train_bits_tag"],
                set_index=self._inputs["io_train_bits_set"],
                need_t=self._inputs["io_train_bits_needT"],
                source=self._inputs["io_train_bits_source"],
                vaddr=self._inputs["io_train_bits_vaddr"],
            )
            if train_ready:
                self.trainings.append(
                    TrainingAcceptance(
                        epoch=self._epoch,
                        cycle=self._cycle,
                        request=request,
                        snapshot=snapshot,
                    )
                )
                self.reference_model.record_observed_acceptance(
                    request,
                    epoch=self._epoch,
                    cycle=self._cycle,
                )
            else:
                self.training_rejections.append(
                    TrainingRejection(
                        epoch=self._epoch,
                        cycle=self._cycle,
                        request=request,
                        snapshot=snapshot,
                    )
                )

        if tlb_request_valid:
            vaddr = self._known_int(
                snapshot, "io_tlb_req_req_bits_vaddr"
            )
            # RTL-derived page-base invariant: low six bits are zero.
            self._alignment_scoreboard.check(
                expected=0,
                actual=vaddr & 0x3F,
            )
            self.tlb_requests.append(
                TlbRequest(
                    epoch=self._epoch,
                    cycle=self._cycle,
                    vaddr=vaddr,
                    snapshot=snapshot,
                )
            )

        if output_valid and self._inputs["io_req_ready"]:
            payload = {
                name: self._known_int(snapshot, name)
                for name in (
                    "io_req_bits_tag",
                    "io_req_bits_set",
                    "io_req_bits_vaddr",
                    "io_req_bits_needT",
                    "io_req_bits_source",
                    "io_req_bits_cdpPfDepth",
                )
            }
            self.outputs.append(
                OutputDelivery(
                    epoch=self._epoch,
                    cycle=self._cycle,
                    payload=MappingProxyType(payload),
                    snapshot=snapshot,
                    sampled_widths=snapshot.widths(),
                )
            )

    async def _next_edge(self, *, record: bool = True) -> PortSnapshot:
        snapshot = await self.monitor.next_rising()
        self._cycle += 1
        self._last_snapshot = snapshot
        if record:
            self._record_edge(snapshot)
        return snapshot

    async def _drive_at_falling(self, values: Mapping[str, int]) -> None:
        if not self._driven_once:
            raise RuntimeError("drive_all() must establish the initial vector")
        unknown = set(values) - set(self._inputs)
        if unknown:
            raise PortBindingError(f"unknown input port(s): {sorted(unknown)}")
        complete = dict(self._inputs)
        complete.update(values)
        self.ports.validate(complete)
        await self.driver.drive_at_falling(complete)
        previous_train_valid = self._inputs["io_train_valid"]
        self._inputs = complete
        if (
            previous_train_valid == 0
            and complete["io_train_valid"] == 1
        ):
            self.trainings_offered.append(
                TrainingOffer(
                    epoch=self._epoch,
                    cycle=self._cycle + 1,
                    request=TrainingRequest(
                        tag=complete["io_train_bits_tag"],
                        set_index=complete["io_train_bits_set"],
                        need_t=complete["io_train_bits_needT"],
                        source=complete["io_train_bits_source"],
                        vaddr=complete["io_train_bits_vaddr"],
                    ),
                )
            )

    async def reset(
        self,
        *,
        hold_cycles: int = 2,
        scan_cycles: int = 256,
        release_high: bool = False,
    ) -> PortSnapshot:
        """Apply active-high reset, release it, and wait the RTL scan window.

        The 256-cycle wait is an inferred RTL contract, not a claim that
        ``io_train_ready`` reports scan completion.  Callers that intentionally
        probe early training can pass ``scan_cycles=0``.  ``release_high``
        deasserts reset immediately after an asserted rising edge instead of at
        the following falling edge.
        """

        if hold_cycles < 1:
            raise ValueError("hold_cycles must be at least one")
        if scan_cycles < 0:
            raise ValueError("scan_cycles must be non-negative")
        if type(release_high) is not bool:
            raise ValueError("release_high must be a bool")

        baseline = idle_inputs()
        baseline["reset"] = 1
        await self.driver.drive_at_falling(baseline)
        self._inputs = baseline
        self._driven_once = True

        # The first asserted-reset edge establishes known controls; recording
        # begins after release so old-session activity cannot leak into the new
        # epoch ledger.
        snapshot = await self._next_edge(record=False)
        for _ in range(hold_cycles - 1):
            snapshot = await self._next_edge(record=False)

        self._inputs["reset"] = 0
        if not release_high:
            await self.driver.drive_at_falling(self._inputs)
        else:
            self.driver.drive_now(self._inputs)
        self._epoch += 1
        self._reset_count += 1
        self.reference_model.reset(epoch=self._epoch)
        snapshot = await self._next_edge()

        for _ in range(scan_cycles):
            snapshot = await self._next_edge()
        return snapshot

    async def step(
        self,
        cycles: int = 1,
        **input_updates: int,
    ) -> PortSnapshot:
        """Advance a bounded number of rising edges with explicit updates."""

        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        if not self._driven_once:
            raise RuntimeError("reset() must drive the initial input vector")
        if input_updates:
            await self._drive_at_falling(input_updates)
        snapshot = self.last_snapshot
        for _ in range(cycles):
            snapshot = await self._next_edge()
        return snapshot

    async def offer_training(
        self,
        request: TrainingRequest | Mapping[str, int],
        *,
        timeout_cycles: int = 64,
    ) -> TrainingAcceptance:
        """Offer one training request and return only after real acceptance.

        Presenting ``io_train_valid`` creates a :class:`TrainingOffer`.  A
        :class:`TrainingAcceptance` is appended only when the sampled
        ``io_train_valid && io_train_ready`` handshake occurs.  Timeout withdraws
        the offer but does not invent an acceptance.
        """

        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise PortBindingError("timeout_cycles must be a positive int")
        normalized = (
            request
            if isinstance(request, TrainingRequest)
            else TrainingRequest.from_mapping(request)
        )
        update = normalized.as_inputs()
        update["io_train_valid"] = 1
        await self._drive_at_falling(update)
        before = len(self.trainings)
        for _ in range(timeout_cycles):
            await self._next_edge()
            if len(self.trainings) > before:
                accepted = self.trainings[-1]
                if accepted.request != normalized:
                    raise RuntimeError(
                        "accepted training payload differs from offered request"
                    )
                await self._drive_at_falling({"io_train_valid": 0})
                await self._next_edge()
                return accepted
        await self._drive_at_falling({"io_train_valid": 0})
        await self._next_edge()
        raise TimeoutError(
            "io_train_valid was not accepted within "
            f"{timeout_cycles} cycles"
        )

    async def stream_training(
        self,
        request: TrainingRequest | Mapping[str, int],
        *,
        accepted_count: int,
        timeout_cycles: int = 4096,
    ) -> list[TrainingAcceptance]:
        """Hold one legal training payload until it is accepted a bounded count of times.

        The valid input stays asserted across consecutive accepted rising
        edges.  This models a producer with one continuous legal stream and
        returns only real ``valid && ready`` events from the environment
        ledger.  The valid input is always withdrawn before returning or
        timing out.
        """

        if type(accepted_count) is not int or accepted_count < 1:
            raise PortBindingError("accepted_count must be a positive int")
        if type(timeout_cycles) is not int or timeout_cycles < accepted_count:
            raise PortBindingError(
                "timeout_cycles must be an int no smaller than accepted_count"
            )
        normalized = (
            request
            if isinstance(request, TrainingRequest)
            else TrainingRequest.from_mapping(request)
        )
        update = normalized.as_inputs()
        update["io_train_valid"] = 1
        await self._drive_at_falling(update)
        before = len(self.trainings)
        accepted: list[TrainingAcceptance] = []
        for _ in range(timeout_cycles):
            await self._next_edge()
            while before < len(self.trainings):
                event = self.trainings[before]
                if event.request != normalized:
                    raise RuntimeError(
                        "accepted training payload differs from streamed request"
                    )
                accepted.append(event)
                before += 1
                if len(accepted) == accepted_count:
                    await self._drive_at_falling({"io_train_valid": 0})
                    await self._next_edge()
                    return accepted
        await self._drive_at_falling({"io_train_valid": 0})
        await self._next_edge()
        raise TimeoutError(
            f"streamed training was accepted {len(accepted)}/{accepted_count} "
            f"times within {timeout_cycles} cycles"
        )

    async def stream_training_sequence(
        self,
        requests: list[TrainingRequest | Mapping[str, int]],
        *,
        timeout_cycles: int = 512,
    ) -> list[TrainingAcceptance]:
        """Hold valid high while advancing through distinct accepted requests.

        Each payload is held until a real ``io_train_valid && io_train_ready``
        rising edge, then replaced before the next rising edge.  This models a
        legal back-to-back producer and records only actual acceptances.
        """

        if not isinstance(requests, list) or not requests:
            raise PortBindingError(
                "requests must be a non-empty list of training requests"
            )
        if type(timeout_cycles) is not int or timeout_cycles < len(requests):
            raise PortBindingError(
                "timeout_cycles must be an int no smaller than len(requests)"
            )
        normalized = [
            item
            if isinstance(item, TrainingRequest)
            else TrainingRequest.from_mapping(item)
            for item in requests
        ]
        update = normalized[0].as_inputs()
        update["io_train_valid"] = 1
        await self._drive_at_falling(update)
        before = len(self.trainings)
        accepted: list[TrainingAcceptance] = []
        index = 0
        for _ in range(timeout_cycles):
            await self._next_edge()
            while before < len(self.trainings):
                event = self.trainings[before]
                expected = normalized[index]
                if event.request != expected:
                    raise RuntimeError(
                        "accepted training payload differs from sequence item "
                        f"{index}: expected {expected}, got {event.request}"
                    )
                accepted.append(event)
                before += 1
                index += 1
                if index == len(normalized):
                    await self._drive_at_falling({"io_train_valid": 0})
                    await self._next_edge()
                    return accepted
                next_update = normalized[index].as_inputs()
                next_update["io_train_valid"] = 1
                await self._drive_at_falling(next_update)
        await self._drive_at_falling({"io_train_valid": 0})
        await self._next_edge()
        raise TimeoutError(
            "streamed training sequence was accepted "
            f"{len(accepted)}/{len(normalized)} times within "
            f"{timeout_cycles} cycles"
        )

    async def send_tlb_response(
        self,
        response: TlbResponse | Mapping[str, int] | None = None,
        *,
        paddr: Any = _MISSING,
        pbmt: Any = _MISSING,
        miss: Any = _MISSING,
        gpf_ld: Any = _MISSING,
        pf_ld: Any = _MISSING,
        af_ld: Any = _MISSING,
        pmp_ld: Any = _MISSING,
        pmp_mmio: Any = _MISSING,
        **unknown_fields: Any,
    ) -> PortSnapshot:
        """Present one complete TLB/PMP response for one rising edge.

        Callers may pass :class:`TlbResponse`, an exact mapping, or all keyword
        fields explicitly.  Unknown, omitted, non-integer, and out-of-range
        fields fail before any DUT pin is driven.  The response valid input is
        withdrawn on the following falling edge; the returned snapshot and its
        ``widths()`` metadata describe the response sampling edge.
        """

        if unknown_fields:
            raise PortBindingError(
                f"unknown TLB response field(s): {sorted(unknown_fields)}"
            )
        keyword_values = {
            "paddr": paddr,
            "pbmt": pbmt,
            "miss": miss,
            "gpf_ld": gpf_ld,
            "pf_ld": pf_ld,
            "af_ld": af_ld,
            "pmp_ld": pmp_ld,
            "pmp_mmio": pmp_mmio,
        }
        supplied_keywords = {
            name: value
            for name, value in keyword_values.items()
            if value is not _MISSING
        }
        if response is not None:
            if supplied_keywords:
                raise PortBindingError(
                    "provide either response or keyword fields, not both"
                )
            normalized = (
                response
                if isinstance(response, TlbResponse)
                else TlbResponse.from_mapping(response)
            )
        else:
            missing = sorted(set(TLB_RESPONSE_WIDTHS) - set(supplied_keywords))
            if missing:
                raise PortBindingError(
                    f"missing TLB response field(s): {missing}"
                )
            normalized = TlbResponse(**supplied_keywords)

        await self._drive_at_falling(normalized.as_inputs())
        snapshot = await self._next_edge()
        await self._drive_at_falling({"io_tlb_req_resp_valid": 0})
        await self._next_edge()
        return snapshot

    async def receive_output(
        self,
        *,
        timeout_cycles: int = 64,
    ) -> OutputDelivery:
        """Consume the first real output handshake not returned by this API.

        A response is consumed only on a sampled ``io_req_valid &&
        io_req_ready`` edge.  If a caller previously produced a delivery with
        ``step``, that already-observed current-epoch response is returned
        first.  The returned :class:`OutputDelivery` records both payload and
        sampled width metadata.
        """

        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise PortBindingError("timeout_cycles must be a positive int")
        while self._output_cursor < len(self.outputs):
            delivery = self.outputs[self._output_cursor]
            self._output_cursor += 1
            if delivery.epoch == self._epoch:
                return delivery

        await self._drive_at_falling({"io_req_ready": 1})
        before = len(self.outputs)
        for _ in range(timeout_cycles):
            await self._next_edge()
            if len(self.outputs) > before:
                delivery = self.outputs[-1]
                self._output_cursor = len(self.outputs)
                await self._drive_at_falling({"io_req_ready": 0})
                await self._next_edge()
                return delivery
        await self._drive_at_falling({"io_req_ready": 0})
        await self._next_edge()
        raise TimeoutError(
            f"io_req_valid was not delivered within {timeout_cycles} cycles"
        )

    async def finish(
        self,
        *,
        observe_cycles: int = 0,
        expect_output_quiet: bool = False,
    ) -> EnvironmentSummary:
        """Stop active offers/ready, observe a bounded tail, and report ledgers.

        Finishing never resets the DUT, injects a TLB response, or emits an
        unrequested training transaction.  Therefore offered-but-unaccepted or
        accepted-but-unreturned obligations remain visible in the ledgers
        instead of being silently settled.
        """

        if type(observe_cycles) is not int or observe_cycles < 0:
            raise PortBindingError("observe_cycles must be a non-negative int")
        if type(expect_output_quiet) is not bool:
            raise PortBindingError("expect_output_quiet must be a bool")
        if not self._driven_once:
            raise RuntimeError("reset() must be called before finish()")
        await self._drive_at_falling(
            {
                "io_train_valid": 0,
                "io_tlb_req_resp_valid": 0,
                "io_req_ready": 0,
            }
        )
        snapshot = await self._next_edge()
        for _ in range(observe_cycles):
            snapshot = await self._next_edge()
        if expect_output_quiet:
            self._alignment_scoreboard.check(
                expected=0,
                actual=self._known_int(snapshot, "io_req_valid"),
            )
        return EnvironmentSummary(
            cycles=self._cycle,
            trainings_offered=len(self.trainings_offered),
            trainings_accepted=len(self.trainings),
            tlb_requests_seen=len(self.tlb_requests),
            outputs_delivered=len(self.outputs),
            reset_count=self._reset_count,
            last_snapshot=snapshot,
        )

    def session_training_offers(self) -> list[TrainingOffer]:
        return [event for event in self.trainings_offered if event.epoch == self._epoch]

    def session_trainings(self) -> list[TrainingAcceptance]:
        return [event for event in self.trainings if event.epoch == self._epoch]

    def session_training_rejections(self) -> list[TrainingRejection]:
        return [
            event
            for event in self.training_rejections
            if event.epoch == self._epoch
        ]

    def session_tlb_requests(self) -> list[TlbRequest]:
        return [event for event in self.tlb_requests if event.epoch == self._epoch]

    def session_outputs(self) -> list[OutputDelivery]:
        return [event for event in self.outputs if event.epoch == self._epoch]

    @staticmethod
    def _validate_output_delivery(delivery: OutputDelivery) -> None:
        if not isinstance(delivery, OutputDelivery):
            raise PortBindingError(
                "output comparison requires an OutputDelivery response"
            )
        validate_expected_output(delivery.payload)
        widths = delivery.sampled_widths
        if not isinstance(widths, Mapping):
            raise PortBindingError("output response has no sampled width mapping")
        unknown = set(widths) - set(OUTPUT_WIDTHS)
        missing = set(OUTPUT_WIDTHS) - set(widths)
        if unknown or missing:
            raise PortBindingError(
                "output response width metadata mismatch; "
                f"unknown={sorted(unknown)}, missing={sorted(missing)}"
            )

    def check_output_widths(
        self,
        matrix_id: str,
        delivery: OutputDelivery,
    ) -> None:
        """Compare sampled response widths with independent specification widths."""

        self._validate_output_delivery(delivery)
        self.check(
            matrix_id,
            expected=dict(OUTPUT_WIDTHS),
            actual=dict(delivery.sampled_widths),
        )

    def check_output_identity(
        self,
        matrix_id: str,
        expected: Mapping[str, int],
        delivery: OutputDelivery,
    ) -> None:
        """Compare every specification-width output field and response payload."""

        expected_payload = validate_expected_output(expected)
        self._validate_output_delivery(delivery)
        self.check(
            matrix_id,
            expected=expected_payload,
            actual=dict(delivery.payload),
        )

    def check_output_sequence(
        self,
        matrix_id: str,
        expected: list[Mapping[str, int]],
        deliveries: list[OutputDelivery],
    ) -> None:
        """Compare order, count, and full payloads as one observed sequence."""

        if not isinstance(expected, list) or not isinstance(deliveries, list):
            raise PortBindingError(
                "output sequence comparison requires expected and deliveries lists"
            )
        normalized_expected = [
            validate_expected_output(item) for item in expected
        ]
        for item in deliveries:
            self._validate_output_delivery(item)
        self.check(
            matrix_id,
            expected=normalized_expected,
            actual=[dict(item.payload) for item in deliveries],
        )

    def decode_output(self, snapshot: PortSnapshot, name: str) -> int:
        """Explicitly decode one sampled output, rejecting X/Z values."""

        if name not in OUTPUT_WIDTHS:
            raise PortBindingError(f"unknown output port: {name!r}")
        return self._known_int(snapshot, name)

    def check_output_quiet(
        self,
        matrix_id: str,
        snapshot: PortSnapshot,
    ) -> None:
        """Compare the two observable output-valid channels at one edge."""

        self.check(
            matrix_id,
            expected={"io_tlb_req_req_valid": 0, "io_req_valid": 0},
            actual={
                "io_tlb_req_req_valid": self._known_int(
                    snapshot, "io_tlb_req_req_valid"
                ),
                "io_req_valid": self._known_int(
                    snapshot, "io_req_valid"
                ),
            },
        )


__all__ = [
    "CLOCK_PORT",
    "DRIVEN_INPUT_WIDTHS",
    "EnvironmentSummary",
    "INPUT_WIDTHS",
    "OUTPUT_PAYLOAD_WIDTHS",
    "OUTPUT_WIDTHS",
    "OutputDelivery",
    "PortBindingError",
    "PortSnapshot",
    "TLB_RESPONSE_WIDTHS",
    "TRAINING_REQUEST_WIDTHS",
    "TlbRequest",
    "TlbResponse",
    "TrainingAcceptance",
    "TrainingOffer",
    "TrainingRejection",
    "TrainingRequest",
    "TransactionPhase",
    "VBestOffsetPrefetchDriver",
    "VBestOffsetPrefetchEnv",
    "VBestOffsetPrefetchMonitor",
    "VBestOffsetPrefetchPorts",
    "idle_inputs",
    "validate_expected_output",
]
