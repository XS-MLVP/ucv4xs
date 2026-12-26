"""L2TLBWrapper transaction environment.

The environment owns one ``Execution`` over ``XCommClockBackend(dut)`` after
registering the ``clock`` pin with ``dut.InitClock("clock")``, and advances one
SYS cycle at a time: inputs are driven in the falling-edge
window, every channel is sampled at ``DriveStable`` (pre-edge) into an immutable
snapshot, the independent ledger updates from that same snapshot, and the edge
commits at ``RisingEdge``.  A custom per-cycle all-channel sampler is used
instead of ReadyValidMonitor because D and R1 have no ready input and multiple
channels must be observed on the same pre-edge snapshot.  Comparisons use the
caller-provided ``ut_check``; expected values come from the specification ledger,
never from DUT internal state.

The public transaction API keeps four events distinct:
``issue_q`` offers a request (issued handle, not accepted),
``wait_q_accepted`` records actual valid&&ready acceptance, ``recv_r0``/
``recv_r1``/``wait_response`` return an observed response carrying the sampled
field widths of this run, and ``finish`` checks that every ledger obligation is
settled.  Transaction payloads are validated against the bound channel field
specs: unknown fields, missing required fields and out-of-range values raise
``TransactionValidationError`` instead of being filled with zeros.
"""

from collections import deque
from dataclasses import dataclass, field as dataclass_field
from enum import Enum
from typing import Dict, Optional

from toffee import DriveStable, Execution, FallingEdge, RisingEdge, XCommClockBackend

from .bundle import CHANNEL_SPECS, L2TLBWrapperBundle
from .checker import CycleSnapshot, IndependentLedger, LedgerStatus

from ...coverage import instantiate_coverage


class TransactionState(str, Enum):
    ISSUED = "issued"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    FINISHED = "finished"


class TransactionValidationError(ValueError):
    """Raised when a transaction payload or legal domain is violated."""


@dataclass
class QRequest:
    """Handle for a Q request; ``state`` distinguishes issued from accepted."""

    channel: int
    vpn: int
    s2xlate: int
    spec_widths: Dict[str, int] = dataclass_field(default_factory=dict)
    state: str = TransactionState.ISSUED.value
    issued_cycle: Optional[int] = None
    accepted_cycle: Optional[int] = None


@dataclass(frozen=True)
class ARequest:
    """Observed A handshake with sampled widths and specification widths."""

    source: int
    address: int
    accepted_cycle: int
    sampled_widths: Dict[str, int]
    spec_widths: Dict[str, int]


@dataclass(frozen=True)
class RResponse:
    """Observed R response; payload values plus this run's sampled widths."""

    channel: int
    cycle: int
    payload: Dict[str, int]
    sampled_widths: Dict[str, int]
    spec_widths: Dict[str, int]
    state: str = TransactionState.RESPONDED.value

    @property
    def width_mismatches(self):
        return {
            field: (self.spec_widths[field], actual)
            for field, actual in self.sampled_widths.items()
            if field in self.spec_widths and self.spec_widths[field] != actual
        }


class L2TLBWrapperEnv:
    """Transaction environment for L2TLBWrapper."""

    INPUT_CHANNELS = tuple(
        name
        for name in CHANNEL_SPECS
        if name.endswith("_in") and name != "clock_in"
    )
    FENCE_REQUIRED_FIELDS = tuple(spec.field for spec in CHANNEL_SPECS["f_in"])
    Q_REQUIRED_FIELDS = ("vpn", "s2xlate")
    D_REQUIRED_FIELDS = ("source", "data", "opcode", "size")

    def __init__(self, dut, ut_check=None, coverage=None, capture_coverage=True):
        self.dut = dut
        self.check = ut_check
        self.ports = L2TLBWrapperBundle(dut)
        self.coverage = coverage if coverage is not None else instantiate_coverage()
        self.capture_coverage = capture_coverage
        self.ledger = IndependentLedger()
        self._inputs = {
            name: {spec.field: 0 for spec in CHANNEL_SPECS[name]}
            for name in self.INPUT_CHANNELS
        }
        self._execution = None
        self._backend = None
        self._cycle = 0
        self._x_errors = []
        self._widths = {}
        self._pending_q = {0: None, 1: None}
        self.last_snapshot: Optional[CycleSnapshot] = None
        self.q_accepted_events = deque()
        self.a_accepted_events = deque()
        self.r0_consumed_events = deque()
        self.r1_consumed_events = deque()
        self.d_event_queue = deque()
        self._prev_wfi_req = 0
        self._internal_cache = {}
        self._make_inputs_immediate()

    def _make_inputs_immediate(self):
        for name in self.INPUT_CHANNELS:
            bundle = getattr(self.ports, name)
            for pin in bundle.values():
                pin.AsImmWrite()

    async def __aenter__(self):
        self.dut.InitClock("clock")
        self._backend = XCommClockBackend(self.dut)
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            if self._backend is not None:
                self._backend.close()

    @staticmethod
    def _channel_fields(channel):
        return {spec.field: spec for spec in CHANNEL_SPECS[channel]}

    @staticmethod
    def _channel_spec_widths(channel):
        return {spec.field: spec.width for spec in CHANNEL_SPECS[channel]}

    @staticmethod
    def _channel_widths(snapshot, channel):
        widths = {}
        for spec in CHANNEL_SPECS[channel]:
            actual = snapshot.widths.get(spec.port)
            if actual is not None:
                widths[spec.field] = actual
        return widths

    def _validate_fields(self, channel, fields, required, allowed):
        specs = self._channel_fields(channel)
        allowed_set = set(allowed)
        unknown = sorted(set(fields) - allowed_set)
        if unknown:
            raise TransactionValidationError(
                f"unknown field(s) for {channel}: {unknown}"
            )
        missing = sorted(set(required) - set(fields))
        if missing:
            raise TransactionValidationError(
                f"missing required field(s) for {channel}: {missing}"
            )
        validated = {}
        for name, value in fields.items():
            spec = specs[name]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise TransactionValidationError(
                    f"field {channel}.{name} expects int, got {type(value).__name__}"
                )
            if not 0 <= value < (1 << spec.width):
                raise TransactionValidationError(
                    f"field {channel}.{name}={value!r} outside {spec.width}-bit range"
                )
            validated[name] = value
        return validated

    def _apply_inputs(self):
        for name in self.INPUT_CHANNELS:
            getattr(self.ports, name).drive(self._inputs[name])

    def _capture(self):
        channels = {}
        widths = {}
        for name, specs in CHANNEL_SPECS.items():
            raw = getattr(self.ports, name).sample()
            values = {}
            for spec in specs:
                lv = raw[spec.field]
                widths[spec.port] = int(lv.width)
                try:
                    values[spec.field] = lv.as_int()
                except Exception as exc:
                    values[spec.field] = None
                    self._x_errors.append(
                        {
                            "cycle": self._cycle,
                            "channel": name,
                            "field": spec.field,
                            "port": spec.port,
                            "error": str(exc),
                        }
                    )
            channels[name] = values
        self._widths = widths
        return CycleSnapshot(cycle=self._cycle, channels=channels, widths=widths)

    async def _step(self, drive=None):
        await FallingEdge(self.dut.clock)
        if drive is not None:
            drive(self)
        self._apply_inputs()
        await DriveStable(self.dut.clock)
        snap = self._capture()
        self.ledger.observe(snap)
        self._record_events(snap)
        if self.capture_coverage:
            self._sample_coverage(snap)
        await RisingEdge(self.dut.clock)
        self.last_snapshot = snap
        self._cycle += 1
        return snap

    def _record_events(self, snap):
        cycle = snap.cycle
        for event in self.ledger.q_accepted:
            if event["cycle"] == cycle:
                self.q_accepted_events.append(event)
        for event in self.ledger.a_accepted:
            if event["cycle"] == cycle:
                self.a_accepted_events.append(event)
        for event in self.ledger.r0_events:
            if event["cycle"] == cycle and event["consumed"]:
                self.r0_consumed_events.append(event)
        for event in self.ledger.r1_events:
            if event["cycle"] == cycle:
                self.r1_consumed_events.append(event)
        for event in self.ledger.d_beats:
            if event["cycle"] == cycle:
                self.d_event_queue.append(event)

    def _sample_coverage(self, snap):
        cov = self.coverage
        reset = snap.ch("reset_in")["reset"]
        if reset:
            self._prev_wfi_req = 0
            return
        for ch in (0, 1):
            qin = snap.ch(f"q{ch}_in")
            qout = snap.ch(f"q{ch}_out")
            if qin["valid"] and qout["ready"]:
                cov.sample_q_event(channel=ch, accepted=True)
            elif qin["valid"] and not qout["ready"]:
                cov.sample_q_event(channel=ch, accepted=False)
        aout = snap.ch("a_out")
        ain = snap.ch("a_in")
        if aout["valid"] and ain["ready"]:
            source = aout["source"]
            if 0 <= source < 8:
                cov.sample_a_handshake(source=source, addr_low6=aout["address"] & 0x3F)
        for event in self.ledger.d_beats:
            if event["cycle"] != snap.cycle:
                continue
            kind = event["kind"]
            source = event.get("source")
            if kind == "double_gap":
                cov.sample_d_beat(kind="double_gap")
            elif 0 <= source < 8:
                cov.sample_d_beat(kind=kind, source=source)
            if kind in ("single", "double_first"):
                opcode = event.get("opcode")
                size = event.get("size")
                if isinstance(opcode, int) and isinstance(size, int) and (opcode & 1):
                    if size < 6:
                        cov.sample_d_classify(kind="opcode1_short_size_single")
                    elif size == 6:
                        cov.sample_d_classify(kind="opcode1_size6_double")
        r0out = snap.ch("r0_out")
        if r0out["resp_valid"]:
            cov.sample_r0_event(consumed=bool(snap.ch("r0_in")["resp_ready"]))
        r1out = snap.ch("r1_out")
        if r1out["resp_valid"]:
            cov.sample_r1_event()
        cov.sample_count_value(count=self.ledger.count)
        a_mask = self.ledger.a_set_mask_this_cycle
        d_mask = self.ledger.d_clear_mask_this_cycle
        if a_mask and d_mask and (a_mask & d_mask):
            cov.sample_wait_event(kind="same_source_priority")
        if a_mask:
            cov.sample_wait_event(kind="set")
        if d_mask:
            cov.sample_wait_event(kind="clear")
        if self.ledger.wait_bits == 0:
            cov.sample_wait_event(kind="empty")
        if self.ledger.settled():
            cov.sample_drain_state(state="settled")
        else:
            cov.sample_drain_state(state="in_flight")
        self._sample_limit_coverage(snap)
        for source in getattr(self.ledger, "flush_sources_this_cycle", []):
            cov.sample_flush_source(source=source)
        if getattr(self.ledger, "flush_this_cycle", False):
            if snap.ch("a_out")["valid"] == 0:
                cov.sample_flush_effect(effect="a_suppressed")
            if getattr(self.ledger, "wait_preserved_this_cycle", False):
                cov.sample_flush_effect(effect="waits_preserved")
            if snap.ch("w_in")["wfiReq"]:
                cov.sample_flush_effect(effect="concur_wfi_flush")
        wfi_req = snap.ch("w_in")["wfiReq"]
        safe = snap.ch("w_out")["wfiSafe"]
        if wfi_req and not self._prev_wfi_req:
            cov.sample_wfi_phase(phase="request_sample")
        hist = self.ledger.wfi_req_history
        if len(hist) >= 2 and hist[-2] and snap.ch("a_out")["valid"] == 0:
            cov.sample_wfi_phase(phase="blocked_gate")
        if safe:
            cov.sample_wfi_phase(phase="safe_asserted")
        if wfi_req and self.ledger.wait_bits != 0:
            cov.sample_drain_trace(trace="waiting")
        if wfi_req and self.ledger.wait_bits == 0:
            cov.sample_drain_trace(trace="drained")
        if self._prev_wfi_req and not wfi_req:
            cov.sample_drain_trace(trace="withdrawn")
        self._prev_wfi_req = wfi_req
        if self.ledger.since_reset <= 7:
            cov.sample_perf_history(phase="masked")
        else:
            cov.sample_perf_history(phase="steady")
        for change in self.ledger.perf_changes:
            if change["cycle"] == snap.cycle:
                cov.sample_perf_change(lane=change["lane"])

    def _sample_limit_coverage(self, snap):
        cov = self.coverage
        q0 = snap.ch("q0_in")
        q1 = snap.ch("q1_in")
        q0r = snap.ch("q0_out")["ready"]
        q1r = snap.ch("q1_out")["ready"]
        pre_count = self.ledger.count_pre
        if q0["valid"] and q1["valid"]:
            if q0r:
                cov.sample_limit_grant(outcome="dual_ch0_only")
        elif q0["valid"] or q1["valid"]:
            accepted = (q0["valid"] and q0r) or (q1["valid"] and q1r)
            if accepted:
                cov.sample_limit_grant(outcome="single_accept")
        else:
            if q0r or q1r:
                cov.sample_limit_grant(outcome="idle_no_accept")
        any_q = bool(q0["valid"] or q1["valid"])
        if pre_count == 40 and any_q and not (q0r or q1r):
            cov.sample_limit_full(outcome="blocked_at_40")
        if pre_count == 40 and self.ledger.r_consumes_this_cycle:
            cov.sample_limit_full(outcome="no_borrow_with_consume")
        if pre_count == 39 and any_q and (q0r or q1r):
            cov.sample_limit_full(outcome="reopened_at_39")

    async def reset(self, cycles=2):
        """Assert reset across cycles, release it, then build two-cycle history."""
        self._pending_q = {0: None, 1: None}
        self.q_accepted_events.clear()
        self.a_accepted_events.clear()
        self.r0_consumed_events.clear()
        self.r1_consumed_events.clear()
        self.d_event_queue.clear()
        self._inputs["q0_in"]["valid"] = 0
        self._inputs["q1_in"]["valid"] = 0
        self._prev_wfi_req = 0
        self._inputs["reset_in"]["reset"] = 1
        for _ in range(cycles):
            await self._step()
        self._inputs["reset_in"]["reset"] = 0
        for _ in range(2):
            await self._step()

    async def run_cycles(self, cycles):
        snap = None
        for _ in range(cycles):
            snap = await self._step()
        return snap

    def issue_q(self, channel, **fields):
        """Place a legal Q request on the pins; returns an issued handle.

        This is the "request issued" event only: it does not advance a cycle,
        does not record acceptance, and does not return a response.
        """
        if channel not in (0, 1):
            raise TransactionValidationError(f"invalid Q channel: {channel!r}")
        name = f"q{channel}_in"
        payload = self._validate_fields(
            name,
            fields,
            required=self.Q_REQUIRED_FIELDS,
            allowed=self.Q_REQUIRED_FIELDS,
        )
        if self._pending_q[channel] is not None:
            raise TransactionValidationError(
                f"Q{channel} already has an issued request pending acceptance"
            )
        self._inputs[name].update({"valid": 1, **payload})
        request = QRequest(
            channel=channel,
            vpn=payload["vpn"],
            s2xlate=payload["s2xlate"],
            spec_widths=self._channel_spec_widths(name),
            state=TransactionState.ISSUED.value,
            issued_cycle=self._cycle,
        )
        self._pending_q[channel] = request
        return request

    async def wait_q_accepted(self, request, *, timeout_cycles=200):
        """Advance until the issued Q request is accepted (valid&&ready)."""
        channel = request.channel
        if self._pending_q.get(channel) is not request:
            raise TransactionValidationError(
                f"Q{channel} request is not the currently issued offer"
            )
        name = f"q{channel}_in"
        try:
            for _ in range(timeout_cycles):
                snap = await self._step()
                qin = snap.ch(name)
                qout = snap.ch(f"q{channel}_out")
                if qin["valid"] and qout["ready"]:
                    request.state = TransactionState.ACCEPTED.value
                    request.accepted_cycle = snap.cycle
                    self._pending_q[channel] = None
                    return request
            raise TimeoutError(
                f"Q{channel} request not accepted within {timeout_cycles} cycles"
            )
        finally:
            if self._pending_q.get(channel) is request:
                self._pending_q[channel] = None
            self._inputs[name]["valid"] = 0

    async def send_q(self, channel, *, timeout_cycles=200, **fields):
        """Issue a request and wait for acceptance only (not response/finish)."""
        request = self.issue_q(channel, **fields)
        return await self.wait_q_accepted(request, timeout_cycles=timeout_cycles)

    async def accept_a(self, *, timeout_cycles=200):
        previous = self._inputs["a_in"]["ready"]
        self._inputs["a_in"]["ready"] = 1
        try:
            for _ in range(timeout_cycles):
                snap = await self._step()
                aout = snap.ch("a_out")
                if aout["valid"] and snap.ch("a_in")["ready"]:
                    return ARequest(
                        source=aout["source"],
                        address=aout["address"],
                        accepted_cycle=snap.cycle,
                        sampled_widths=self._channel_widths(snap, "a_out"),
                        spec_widths=self._channel_spec_widths("a_out"),
                    )
            raise TimeoutError(
                f"A handshake not observed within {timeout_cycles} cycles"
            )
        finally:
            self._inputs["a_in"]["ready"] = previous

    def _require_outstanding_a_source(self, source):
        if not ((self.ledger.wait_bits >> source) & 1):
            raise TransactionValidationError(
                f"D return for source {source} has no outstanding accepted A "
                f"request (wait_bits={self.ledger.wait_bits:#06x})"
            )

    def drive_d(self, source=None, **fields):
        payload_fields = dict(fields)
        if source is not None:
            if "source" in payload_fields:
                raise TransactionValidationError("D source given twice")
            payload_fields["source"] = source
        payload = self._validate_fields(
            "d_in",
            payload_fields,
            required=self.D_REQUIRED_FIELDS,
            allowed=self.D_REQUIRED_FIELDS,
        )
        self._require_outstanding_a_source(payload["source"])
        self._inputs["d_in"].update({"valid": 1, **payload})
        return payload

    def clear_d(self):
        self._inputs["d_in"]["valid"] = 0

    async def send_d(self, source=None, **fields):
        self.drive_d(source=source, **fields)
        try:
            return await self._step()
        finally:
            self.clear_d()

    async def send_d_double(self, gap_cycles=0, **fields):
        required = ("source", "low_data", "high_data", "opcode", "size")
        unknown = sorted(set(fields) - set(required))
        if unknown:
            raise TransactionValidationError(
                f"unknown field(s) for d_in.double: {unknown}"
            )
        missing = sorted(set(required) - set(fields))
        if missing:
            raise TransactionValidationError(
                f"missing required field(s) for d_in.double: {missing}"
            )
        source = fields["source"]
        low_data = fields["low_data"]
        high_data = fields["high_data"]
        opcode = fields["opcode"]
        size = fields["size"]
        low_payload = self._validate_fields(
            "d_in",
            {"source": source, "data": low_data, "opcode": opcode, "size": size},
            required=self.D_REQUIRED_FIELDS,
            allowed=self.D_REQUIRED_FIELDS,
        )
        self._validate_fields(
            "d_in",
            {"source": source, "data": high_data, "opcode": opcode, "size": size},
            required=self.D_REQUIRED_FIELDS,
            allowed=self.D_REQUIRED_FIELDS,
        )
        if not (low_payload["opcode"] & 1) or low_payload["size"] < 6:
            raise TransactionValidationError(
                "double D beats require opcode LSB=1 and size>=6, got "
                f"opcode={low_payload['opcode']} size={low_payload['size']}"
            )
        if not isinstance(gap_cycles, int) or gap_cycles < 0:
            raise TransactionValidationError("gap_cycles must be a non-negative int")
        await self.send_d(
            source=low_payload["source"],
            data=low_payload["data"],
            opcode=low_payload["opcode"],
            size=low_payload["size"],
        )
        for _ in range(gap_cycles):
            await self._step()
        await self.send_d(
            source=low_payload["source"],
            data=high_data,
            opcode=low_payload["opcode"],
            size=low_payload["size"],
        )

    def _response_payload(self, snapshot, channel_name):
        rout = snapshot.ch(channel_name)
        return {k: v for k, v in rout.items() if k != "resp_valid"}

    def response_from_snapshot(self, snapshot, channel):
        """Build an RResponse from a pre-edge snapshot without consuming it."""
        if channel not in (0, 1):
            raise TransactionValidationError(f"invalid response channel: {channel!r}")
        name = f"r{channel}_out"
        return RResponse(
            channel=channel,
            cycle=snapshot.cycle,
            payload=self._response_payload(snapshot, name),
            sampled_widths=self._channel_widths(snapshot, name),
            spec_widths=self._channel_spec_widths(name),
        )

    async def recv_r0(self, *, timeout_cycles=200, ready=True):
        self._inputs["r0_in"]["resp_ready"] = 1 if ready else 0
        for _ in range(timeout_cycles):
            snap = await self._step()
            rout = snap.ch("r0_out")
            rin = snap.ch("r0_in")
            if rout["resp_valid"] and rin["resp_ready"]:
                return RResponse(
                    channel=0,
                    cycle=snap.cycle,
                    payload=self._response_payload(snap, "r0_out"),
                    sampled_widths=self._channel_widths(snap, "r0_out"),
                    spec_widths=self._channel_spec_widths("r0_out"),
                )
        raise TimeoutError(
            f"R0 response not consumed within {timeout_cycles} cycles"
        )

    async def recv_r1(self, *, timeout_cycles=200):
        for _ in range(timeout_cycles):
            snap = await self._step()
            rout = snap.ch("r1_out")
            if rout["resp_valid"]:
                return RResponse(
                    channel=1,
                    cycle=snap.cycle,
                    payload=self._response_payload(snap, "r1_out"),
                    sampled_widths=self._channel_widths(snap, "r1_out"),
                    spec_widths=self._channel_spec_widths("r1_out"),
                )
        raise TimeoutError(
            f"R1 response not observed within {timeout_cycles} cycles"
        )

    async def wait_response(self, channel, *, timeout_cycles=200, ready=True):
        """Wait for an observed/consumed response; distinct from finish."""
        if channel == 0:
            return await self.recv_r0(timeout_cycles=timeout_cycles, ready=ready)
        if channel == 1:
            return await self.recv_r1(timeout_cycles=timeout_cycles)
        raise TransactionValidationError(f"invalid response channel: {channel!r}")

    @staticmethod
    def _bit(name, value):
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int) and value in (0, 1):
            return value
        raise TransactionValidationError(f"{name} must be 0 or 1, got {value!r}")

    def deassert_q(self, channel):
        if channel not in (0, 1):
            raise TransactionValidationError(f"invalid Q channel: {channel!r}")
        self._inputs[f"q{channel}_in"]["valid"] = 0
        self._pending_q[channel] = None

    def read_internal(self, name, *, fallback_width=64):
        if name not in self._internal_cache:
            # Picker derives the wrapper instance name from the recipe's export.
            export = type(self.dut).__name__.removeprefix("DUT")
            path = f"{export}_top.L2TLBWrapper.ptw.{name}"
            signal = self.dut.GetInternalSignal(path)
            if signal is None:
                raise RuntimeError(f"internal signal not found: {path}")
            self._internal_cache[name] = signal
        signal = self._internal_cache[name]
        value = int(signal.AsInt64())
        width = int(signal.W())
        return value & ((1 << (width if width > 0 else fallback_width)) - 1)

    def read_tlb_counter(self):
        return self.read_internal("tlbCounter")

    def read_waiting_resp(self, source):
        return self.read_internal(f"waiting_resp_{source}")

    def set_a_ready(self, ready):
        self._inputs["a_in"]["ready"] = self._bit("a_in.ready", ready)

    def response_supports_backpressure(self, channel: int) -> bool:
        """Report whether the native response channel has a ready input."""
        return hasattr(self.dut, f"io_tlb_{channel}_resp_ready")

    def set_r0_ready(self, ready):
        self._inputs["r0_in"]["resp_ready"] = self._bit("r0_in.resp_ready", ready)

    def set_wfi(self, req):
        self._inputs["w_in"]["wfiReq"] = self._bit("w_in.wfiReq", req)

    def set_fence(self, **fields):
        payload = self._validate_fields(
            "f_in",
            fields,
            required=self.FENCE_REQUIRED_FIELDS,
            allowed=self.FENCE_REQUIRED_FIELDS,
        )
        self._inputs["f_in"].update(payload)
        return payload

    async def pulse_fence(self, cycles=1, **fields):
        if "valid" in fields and int(fields["valid"]) != 1:
            raise TransactionValidationError("pulse_fence requires valid=1")
        payload = dict(fields)
        payload["valid"] = 1
        self.set_fence(**payload)
        try:
            for _ in range(cycles):
                await self._step()
        finally:
            self._inputs["f_in"]["valid"] = 0

    def set_csr(self, **fields):
        payload = self._validate_fields(
            "c_in",
            fields,
            required=(),
            allowed=tuple(spec.field for spec in CHANNEL_SPECS["c_in"]),
        )
        self._inputs["c_in"].update(payload)
        return dict(payload)

    def csr(self):
        return dict(self._inputs["c_in"])

    async def write_distribute_csr(self, addr, data):
        """One distributed CSR write followed by settle cycles."""
        payload = self._validate_fields(
            "c_in",
            {
                "distributeCsr_w_valid": 1,
                "distributeCsr_w_bits_addr": addr,
                "distributeCsr_w_bits_data": data,
            },
            required=(
                "distributeCsr_w_valid",
                "distributeCsr_w_bits_addr",
                "distributeCsr_w_bits_data",
            ),
            allowed=(
                "distributeCsr_w_valid",
                "distributeCsr_w_bits_addr",
                "distributeCsr_w_bits_data",
            ),
        )
        self._inputs["c_in"].update(payload)
        await self._step()
        self._inputs["c_in"]["distributeCsr_w_valid"] = 0
        await self._step()
        await self._step()

    async def configure_pmp_allow_all(self):
        """Allow S/U accesses through PMP/PMA entry 0 (NAPOT, RWX, cacheable)."""
        await self.write_distribute_csr(0x3B0, (1 << 46) - 1)
        await self.write_distribute_csr(0x3A0, 0x1F)
        await self.write_distribute_csr(0x7C8, (1 << 46) - 1)
        await self.write_distribute_csr(0x7C0, 0x7F)

    def read_child_perf(self) -> tuple[int, ...]:
        """Sample the 19 performance lanes at the child L2TLB instance."""
        return tuple(
            self.read_internal(f"io_perf_{index}_value", fallback_width=6)
            for index in range(19)
        )

    def read_perf(self):
        raw = self.ports.p_out.sample()
        return {f"perf_{i}": raw[f"perf_{i}"].as_int() for i in range(19)}

    def read_wfi_safe(self):
        return self.ports.w_out.sample()["wfiSafe"].as_int()

    def width_mismatches(self):
        return self.ports.width_mismatches()

    def check_value(self, label, expected, actual):
        if self.check is None:
            if expected != actual:
                raise AssertionError(f"{label}: expected {expected!r}, actual {actual!r}")
            return
        self.check(label, expected=expected, actual=actual)

    def check_invariants(self):
        """Compare protocol invariants reconstructed by the ledger against zero violations."""
        violations = self.ledger.violations
        if self.check is None:
            if violations:
                raise AssertionError(f"ledger violations: {violations[:5]!r}")
            return violations
        self.check("M-ENV-QHOLD", expected=[], actual=self.ledger.violations_of("Q_HOLD"))
        self.check("M-ENV-DSRC", expected=[], actual=self.ledger.violations_of("D_INTERLEAVE"))
        self.check("M-FLOW-AALIGN", expected=[], actual=self.ledger.violations_of("A_ALIGN"))
        self.check("M-FLOW-COUNT", expected=[], actual=self.ledger.violations_of("COUNT_RANGE"))
        return violations

    async def finish(self, timeout_cycles=200, observe_cycles=1):
        """Wait for all ledger obligations to settle and observe a quiet tail."""
        for _ in range(timeout_cycles):
            if self.ledger.settled():
                break
            await self._step()
        else:
            raise TimeoutError(
                f"outstanding obligations after {timeout_cycles} cycles: "
                f"count={self.ledger.count} wait_bits={self.ledger.wait_bits:#x}"
            )
        for _ in range(observe_cycles):
            await self._step()
        if not self.ledger.settled():
            raise AssertionError(
                f"ledger not settled after tail observation: "
                f"count={self.ledger.count} wait_bits={self.ledger.wait_bits:#x}"
            )
        return self.ledger.status()


def bind_wrapper(dut):
    return L2TLBWrapperBundle(dut)


__all__ = [
    "ARequest",
    "CHANNEL_SPECS",
    "CycleSnapshot",
    "L2TLBWrapperBundle",
    "L2TLBWrapperEnv",
    "LedgerStatus",
    "QRequest",
    "RResponse",
    "TransactionState",
    "TransactionValidationError",
    "bind_wrapper",
]
