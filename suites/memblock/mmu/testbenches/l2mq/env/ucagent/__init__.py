"""Test environment for the L2TlbMissQueue DUT.

The module binds the real compiled DUT ports into separate input/output
transaction bundles, owns the single clock/execution driver, samples every
rising-edge pre-snapshot on all channels, compares against an independent
reference queue built only from port handshake history, and feeds the formal
coverage groups.

Functional transactions use ``Bundle.bind`` with string port names so the same
path accepts whatever width the current build exposes. The independent
spec-width check uses ``Field(width=...)`` so a cropped or restored port is
reported explicitly instead of being baked into initialization.
"""

from __future__ import annotations

import sys
from collections import deque
from dataclasses import dataclass
from typing import Mapping

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.l2mq.coverage import instantiate_coverage

DUT_NAME = "L2TlbMissQueue"
QUEUE_DEPTH = 40
VPN_WIDTH = 38

CLOCK_PORT = "clock"

# Transaction field -> real compiled port name (inputs driven by the testbench).
INPUT_PORTS = {
    "reset": "reset",
    "sfence_valid": "io_sfence_valid",
    "csr_satp_changed": "io_csr_satp_changed",
    "csr_vsatp_changed": "io_csr_vsatp_changed",
    "csr_hgatp_changed": "io_csr_hgatp_changed",
    "csr_priv_virt_changed": "io_csr_priv_virtChanged",
    "in_valid": "io_in_valid",
    "in_vpn": "io_in_bits_req_info_vpn",
    "in_s2xlate": "io_in_bits_req_info_s2xlate",
    "in_source": "io_in_bits_req_info_source",
    "in_is_llptw": "io_in_bits_isLLptw",
    "out_ready": "io_out_ready",
}

# Transaction field -> real compiled port name (outputs observed from the DUT).
OUTPUT_PORTS = {
    "in_ready": "io_in_ready",
    "out_valid": "io_out_valid",
    "out_vpn": "io_out_bits_req_info_vpn",
    "out_s2xlate": "io_out_bits_req_info_s2xlate",
    "out_source": "io_out_bits_req_info_source",
    "out_is_hptw_req": "io_out_bits_isHptwReq",
    "out_is_llptw": "io_out_bits_isLLptw",
    "out_hptw_id": "io_out_bits_hptwId",
}

# Flush source label -> input bundle field / real compiled invalidate port.
FLUSH_FIELDS = {
    "sfence": "sfence_valid",
    "satp": "csr_satp_changed",
    "vsatp": "csr_vsatp_changed",
    "hgatp": "csr_hgatp_changed",
    "priv_virt": "csr_priv_virt_changed",
}
FLUSH_PORTS = {label: INPUT_PORTS[field] for label, field in FLUSH_FIELDS.items()}

# Spec widths confirmed from L2TlbMissQueue/component_spec.md (appendix A /
# current port check table) and L2TlbMissQueue/rtl/L2TlbMissQueue.sv:2-24.
SPEC_PORT_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "io_sfence_valid": 1,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_changed": 1,
    "io_csr_priv_virtChanged": 1,
    "io_in_ready": 1,
    "io_in_valid": 1,
    "io_in_bits_req_info_vpn": 38,
    "io_in_bits_req_info_s2xlate": 2,
    "io_in_bits_req_info_source": 2,
    "io_in_bits_isLLptw": 1,
    "io_out_ready": 1,
    "io_out_valid": 1,
    "io_out_bits_req_info_vpn": 38,
    "io_out_bits_req_info_s2xlate": 2,
    "io_out_bits_req_info_source": 2,
    "io_out_bits_isHptwReq": 1,
    "io_out_bits_isLLptw": 1,
    "io_out_bits_hptwId": 3,
}

# Spec direction for every real port: "in" driven by the testbench, "out"
# observed from the DUT. Clock is owned by the timing backend, not the input bundle.
SPEC_PORT_DIRECTIONS = {
    CLOCK_PORT: "in",
    **{port: "in" for port in INPUT_PORTS.values()},
    **{port: "out" for port in OUTPUT_PORTS.values()},
}


def spec_width_schema() -> dict[str, Field]:
    """Field schema that asserts the full spec width of every DUT port."""
    fields = {CLOCK_PORT: CLOCK_PORT, **INPUT_PORTS, **OUTPUT_PORTS}
    return {
        field: Field(port, width=SPEC_PORT_WIDTHS[port])
        for field, port in fields.items()
    }


def _require_int(name: str, value, width: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")
    return value


@dataclass(frozen=True)
class Request:
    """One upstream push request (four input fields)."""

    vpn: int
    s2xlate: int
    source: int
    is_llptw: int

    def __post_init__(self):
        _require_int("vpn", self.vpn, VPN_WIDTH)
        _require_int("s2xlate", self.s2xlate, 2)
        _require_int("source", self.source, 2)
        _require_int("is_llptw", self.is_llptw, 1)

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.vpn, self.s2xlate, self.source, self.is_llptw)


@dataclass(frozen=True)
class QueuedRequest:
    """An accepted request with its acceptance-event identity."""

    identity: int
    vpn: int
    s2xlate: int
    source: int
    is_llptw: int

    def output_tuple(self) -> tuple[int, int, int, int, int, int]:
        # Component spec: isHptwReq (bit 4) and hptwId (bits 2:0) are zero.
        return (self.vpn, self.s2xlate, self.source, 0, self.is_llptw, 0)


class ReferenceQueue:
    """Independent software FIFO built only from port acceptance/delivery history."""

    def __init__(self) -> None:
        self._entries: deque[QueuedRequest] = deque()
        self._blocked: set[int] = set()
        self._next_identity = 0
        self.accept_total = 0

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def head(self) -> QueuedRequest | None:
        return self._entries[0] if self._entries else None

    @property
    def entries(self) -> tuple[QueuedRequest, ...]:
        return tuple(self._entries)

    def expected_ready(self) -> int:
        return int(len(self._entries) < QUEUE_DEPTH)

    def expected_valid(self) -> int:
        return int(len(self._entries) > 0)

    def accept(self, request: Request) -> QueuedRequest:
        item = QueuedRequest(
            identity=self._next_identity,
            vpn=request.vpn,
            s2xlate=request.s2xlate,
            source=request.source,
            is_llptw=request.is_llptw,
        )
        self._next_identity += 1
        self._entries.append(item)
        self.accept_total += 1
        return item

    def deliver(self) -> QueuedRequest:
        if not self._entries:
            raise IndexError("deliver from empty reference queue")
        item = self._entries.popleft()
        self._blocked.discard(item.identity)
        return item

    def mark_blocked(self) -> None:
        if self._entries:
            self._blocked.add(self._entries[0].identity)

    def was_blocked(self, identity: int) -> bool:
        return identity in self._blocked

    def clear(self) -> None:
        self._entries.clear()
        self._blocked.clear()


def expected_cycle_state(model: ReferenceQueue):
    """Independent expected pre-edge ready/valid/head state."""
    head = model.head.output_tuple() if len(model) > 0 else None
    return (model.expected_ready(), model.expected_valid(), head)


def actual_cycle_state(*, in_ready: int, out_valid: int, head):
    """Decoded pre-edge actual state from the DUT snapshot."""
    return (
        int(in_ready),
        int(out_valid),
        tuple(head) if head is not None else None,
    )


def compare_cycle_state(
    model: ReferenceQueue,
    *,
    in_ready: int,
    out_valid: int,
    head,
    scoreboard: Scoreboard | None = None,
):
    """Compare one decoded cycle state against the independent model.

    Raises ``ScoreboardMismatch`` at this comparison point on any difference.
    """
    expected = expected_cycle_state(model)
    actual = actual_cycle_state(in_ready=in_ready, out_valid=out_valid, head=head)
    checker = scoreboard if scoreboard is not None else Scoreboard("L2TlbMissQueue.cycle")
    checker.check(expected=expected, actual=actual)
    return expected, actual


@dataclass(frozen=True)
class MonitorSample:
    """Immutable all-channel snapshot taken at the pre-edge drive window."""

    inputs: object
    outputs: object
    clock_level: int
    sample_widths: dict[str, int]


@dataclass(frozen=True)
class CycleResult:
    """Result of one full clock cycle processed by the environment."""

    cycle: int
    occupancy_before: int
    in_valid: int
    in_ready: int
    out_valid: int
    out_ready: int
    accepted: bool
    delivered: bool
    accepted_request: QueuedRequest | None
    delivered_request: QueuedRequest | None
    expected_state: tuple
    actual_state: tuple
    reset_active: bool
    flush_active: bool
    clock_level: int
    sample_widths: dict[str, int]


class L2TlbMissQueuePorts:
    """Bind all real DUT pins once and keep input/output ownership separate."""

    def __init__(self, dut):
        self.dut = dut
        self.clock = dut.clock
        self.inputs = Bundle.bind(dut, INPUT_PORTS)
        self.outputs = Bundle.bind(dut, OUTPUT_PORTS)
        self._clock_probe = Bundle(clock=dut.clock)
        self._inputs_claimed = False
        self._validate_directions()

    def _validate_directions(self) -> None:
        """Reject missing fields, wrong direction and drive-ownership conflicts."""
        import xspcomm as xsp

        problems = []
        for field, port in INPUT_PORTS.items():
            xdata = getattr(self.dut, port)
            if xdata.mIOType != xsp.XData.In:
                problems.append(
                    f"input field {field} -> {port} is not an input (mIOType={xdata.mIOType})"
                )
        for field, port in OUTPUT_PORTS.items():
            xdata = getattr(self.dut, port)
            if xdata.mIOType != xsp.XData.Out:
                problems.append(
                    f"output field {field} -> {port} is not an output (mIOType={xdata.mIOType})"
                )
        if self.clock.mIOType != xsp.XData.In:
            problems.append(f"clock pin {CLOCK_PORT} is not an input")
        if problems:
            raise ValueError("port direction/ownership mismatch: " + "; ".join(problems))

    def claim_inputs(self) -> None:
        """Grant single-driver ownership of the input bundle."""
        if self._inputs_claimed:
            raise RuntimeError("input bundle already claimed by another driver")
        self._inputs_claimed = True

    def sample_inputs(self):
        return self.inputs.sample()

    def sample_outputs(self):
        return self.outputs.sample()

    def widths_from_snapshots(
        self, input_snapshot, output_snapshot, clock_snapshot
    ) -> dict[str, int]:
        """Record the readable width of every port from one sampled snapshot."""
        widths = {CLOCK_PORT: clock_snapshot["clock"].width}
        for field, port in INPUT_PORTS.items():
            widths[port] = input_snapshot[field].width
        for field, port in OUTPUT_PORTS.items():
            widths[port] = output_snapshot[field].width
        return widths

    def sample_clock(self):
        return self._clock_probe.sample()

    def actual_widths(self) -> dict[str, int]:
        """Read the actual readable width of every bound port from live snapshots."""
        input_snapshot = self.inputs.sample()
        output_snapshot = self.outputs.sample()
        clock_snapshot = self.sample_clock()
        return self.widths_from_snapshots(input_snapshot, output_snapshot, clock_snapshot)

    def width_differences(self) -> list[tuple[str, int, int | None]]:
        """Return (port, spec_width, actual_width) for every width difference."""
        actual = self.actual_widths()
        return [
            (port, spec_width, actual.get(port))
            for port, spec_width in SPEC_PORT_WIDTHS.items()
            if actual.get(port) != spec_width
        ]

    def check_spec_widths(self):
        """Bind with explicit spec widths so a cropped/restored port raises."""
        return Bundle.bind(self.dut, spec_width_schema())


class L2TlbMissQueueDriver:
    """Single owner of the DUT input pins for the timing environment."""

    def __init__(self, ports: L2TlbMissQueuePorts):
        self.ports = ports
        ports.claim_inputs()
        for pin in ports.inputs.values():
            pin.AsImmWrite()

    def _full_values(
        self,
        *,
        reset: int = 0,
        flush: Mapping[str, int] | None = None,
        in_valid: int = 0,
        req=None,
        out_ready: int = 0,
    ) -> dict[str, int]:
        values = {name: 0 for name in INPUT_PORTS}
        values["reset"] = _require_int("reset", reset, 1)
        values["out_ready"] = _require_int("out_ready", out_ready, 1)
        values["in_valid"] = _require_int("in_valid", in_valid, 1)
        if flush:
            for label, level in flush.items():
                if label not in FLUSH_FIELDS:
                    raise KeyError(f"unknown flush source {label!r}")
                values[FLUSH_FIELDS[label]] = _require_int(f"flush[{label}]", level, 1)
        if req is not None:
            if isinstance(req, Mapping):
                req = Request(**req)
            if not isinstance(req, Request):
                raise TypeError(f"req must be Request or mapping, got {type(req).__name__}")
            values["in_vpn"] = req.vpn
            values["in_s2xlate"] = req.s2xlate
            values["in_source"] = req.source
            values["in_is_llptw"] = req.is_llptw
        return values

    def prepare(self, **kwargs) -> dict[str, int]:
        """Validate and build a full input vector without touching the DUT."""
        return self._full_values(**kwargs)

    def apply(self, values: Mapping[str, int]) -> dict[str, int]:
        self.ports.inputs.drive(dict(values))
        return dict(values)

    def drive(self, **kwargs) -> dict[str, int]:
        return self.apply(self.prepare(**kwargs))


class L2TlbMissQueueMonitor:
    """Capture immutable pre-edge all-channel snapshots.

    The DUT's ready/valid/flush handshake must be compared on the same pre-edge
    sample that the independent model updates from. The environment drives in
    the explicit falling-edge window, awaits combinational settle, and then
    takes this snapshot; a generic trigger-driven SamplingMonitor cannot order
    those three steps for every cycle.
    """

    def __init__(self, ports: L2TlbMissQueuePorts):
        self.ports = ports

    def sample(self) -> MonitorSample:
        inputs = self.ports.inputs.sample()
        outputs = self.ports.outputs.sample()
        clock_snapshot = self.ports.sample_clock()
        return MonitorSample(
            inputs=inputs,
            outputs=outputs,
            clock_level=int(self.ports.clock.value),
            sample_widths=self.ports.widths_from_snapshots(
                inputs, outputs, clock_snapshot
            ),
        )


class L2TlbMissQueueEnv:
    """Public transaction environment for one real DUT instance."""

    def __init__(self, dut, *, ut_check=None, coverage=None):
        self.dut = dut
        if not dut.GetXClock().HasClockPin(dut.clock):
            dut.InitClock("clock")
        self.ports = L2TlbMissQueuePorts(dut)
        self.driver = L2TlbMissQueueDriver(self.ports)
        self.monitor = L2TlbMissQueueMonitor(self.ports)
        self.model = ReferenceQueue()
        self.coverage = coverage if coverage is not None else instantiate_coverage()
        self.ut_check = ut_check
        self.scoreboard = Scoreboard("L2TlbMissQueue.cycle")
        self._backend = None
        self._execution_cm = None
        self._cycle = 0
        self._reset_high = False
        self.cycle_history: deque[CycleResult] = deque(maxlen=4096)
        self.accepted_history: list[QueuedRequest] = []
        self.delivered_history: list[QueuedRequest] = []

    async def __aenter__(self):
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution_cm = Execution(self._backend)
        await self._execution_cm.__aenter__()
        try:
            self.driver.drive(reset=0, in_valid=0, out_ready=0)
            await CombStable()
        except BaseException:
            try:
                await self._execution_cm.__aexit__(*sys.exc_info())
            finally:
                self._backend.close()
                self._backend = None
                self._execution_cm = None
            raise
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._execution_cm is not None:
                await self._execution_cm.__aexit__(exc_type, exc, tb)
        finally:
            if self._backend is not None:
                self._backend.close()
                self._backend = None
                self._execution_cm = None

    @staticmethod
    def _normalize_flush(flush) -> dict[str, int]:
        if flush is None:
            return {}
        if isinstance(flush, str):
            return {flush: 1}
        if isinstance(flush, (set, frozenset, list, tuple)):
            return {label: 1 for label in flush}
        if isinstance(flush, Mapping):
            return dict(flush)
        raise TypeError("flush must be None, a label, an iterable of labels, or a mapping")

    def check_widths(self) -> dict[str, int]:
        """Verify the current build exposes every port at its spec width."""
        differences = self.ports.width_differences()
        if differences:
            details = ", ".join(
                f"{port}: spec={spec} actual={actual}"
                for port, spec, actual in differences
            )
            raise AssertionError(f"port width differs from spec: {details}")
        return self.ports.actual_widths()

    def expected_widths(self) -> dict[str, int]:
        """Independent spec-width expectation for every bound port."""
        return dict(SPEC_PORT_WIDTHS)

    def check_spec_widths(self):
        """Bind every port with Field(width=spec) so cropped/restored bits raise."""
        return self.ports.check_spec_widths()

    async def cycle(
        self,
        *,
        in_valid: int = 0,
        req=None,
        out_ready: int = 0,
        reset: int = 0,
        flush: Mapping[str, int] | None = None,
        check_id: str | None = None,
    ) -> CycleResult:
        """Drive one cycle, sample pre-edge state, compare and update the model."""
        if self._backend is None:
            raise RuntimeError("enter the environment with 'async with env' before cycle()")
        flush_map = self._normalize_flush(flush)
        values = self.driver.prepare(
            reset=reset,
            flush=flush_map,
            in_valid=in_valid,
            req=req,
            out_ready=out_ready,
        )
        await FallingEdge(self.ports.clock)
        self.driver.apply(values)
        reset_active = bool(reset)
        if reset_active and not self._reset_high:
            # Async reset takes effect between the previous and upcoming edge.
            self.model.clear()
            self.coverage.sample_async_reset()
        self._reset_high = reset_active
        await CombStable()

        sample = self.monitor.sample()
        in_vals = {name: sample.inputs[name].as_int() for name in INPUT_PORTS}
        in_ready = sample.outputs["in_ready"].as_int()
        out_valid = sample.outputs["out_valid"].as_int()
        if out_valid:
            actual_head = (
                sample.outputs["out_vpn"].as_int(),
                sample.outputs["out_s2xlate"].as_int(),
                sample.outputs["out_source"].as_int(),
                sample.outputs["out_is_hptw_req"].as_int(),
                sample.outputs["out_is_llptw"].as_int(),
                sample.outputs["out_hptw_id"].as_int(),
            )
        else:
            actual_head = None

        n = len(self.model)
        expected_state = expected_cycle_state(self.model)
        actual_state = actual_cycle_state(
            in_ready=in_ready, out_valid=out_valid, head=actual_head
        )

        in_valid_val = in_vals["in_valid"]
        out_ready_val = in_vals["out_ready"]
        port_accept = bool(in_valid_val and in_ready)
        port_deliver = bool(out_valid and out_ready_val)
        flush_sources = {
            FLUSH_PORTS[label]: in_vals[field]
            for label, field in FLUSH_FIELDS.items()
        }
        flush_active = any(flush_sources.values())

        # 1) Save actual observations to coverage before comparisons can abort.
        self.coverage.sample_cycle(
            n=n,
            in_valid=in_valid_val,
            in_ready=in_ready,
            out_valid=out_valid,
            out_ready=out_ready_val,
            accepted=port_accept,
            delivered=port_deliver,
            reset_active=reset_active,
            flush_sources=flush_sources,
        )
        if (
            (not reset_active)
            and (not flush_active)
            and port_deliver
            and n > 0
            and actual_head is not None
        ):
            head = self.model.head
            self.coverage.sample_delivery(
                vpn=actual_head[0],
                is_llptw=actual_head[4],
                was_blocked=self.model.was_blocked(head.identity),
            )
        if (not reset_active) and (not flush_active) and n > 0 and not out_ready_val:
            self.model.mark_blocked()

        # 2) Independent comparison at the pre-edge sampling point.
        if check_id is not None and self.ut_check is not None:
            self.ut_check(check_id, expected=expected_state, actual=actual_state)
        else:
            self.scoreboard.check(expected=expected_state, actual=actual_state)

        # 3) Update the independent model for the upcoming rising edge.
        accepted_request = None
        delivered_request = None
        if reset_active:
            self.model.clear()
        elif flush_active:
            if port_deliver and n > 0:
                delivered_request = self.model.head
            self.model.clear()
        else:
            if port_deliver and n > 0:
                delivered_request = self.model.deliver()
            if port_accept:
                accepted_request = self.model.accept(
                    Request(
                        vpn=in_vals["in_vpn"],
                        s2xlate=in_vals["in_s2xlate"],
                        source=in_vals["in_source"],
                        is_llptw=in_vals["in_is_llptw"],
                    )
                )
        if accepted_request is not None:
            self.accepted_history.append(accepted_request)
        if delivered_request is not None:
            self.delivered_history.append(delivered_request)

        await RisingEdge(self.ports.clock)
        await CombStable()

        result = CycleResult(
            cycle=self._cycle,
            occupancy_before=n,
            in_valid=in_valid_val,
            in_ready=in_ready,
            out_valid=out_valid,
            out_ready=out_ready_val,
            accepted=port_accept,
            delivered=port_deliver,
            accepted_request=accepted_request,
            delivered_request=delivered_request,
            expected_state=expected_state,
            actual_state=actual_state,
            reset_active=reset_active,
            flush_active=flush_active,
            clock_level=sample.clock_level,
            sample_widths=sample.sample_widths,
        )
        self._cycle += 1
        self.cycle_history.append(result)
        return result

    async def reset(self, *, hold_cycles: int = 2, in_valid: int = 0, req=None):
        """Assert async reset between edges, hold, then release before an edge."""
        results = [await self.cycle(reset=1, in_valid=in_valid, req=req, out_ready=0)]
        for _ in range(max(0, hold_cycles - 1)):
            results.append(
                await self.cycle(reset=1, in_valid=in_valid, req=req, out_ready=0)
            )
        results.append(await self.cycle(reset=0, in_valid=0, req=None, out_ready=0))
        return results

    async def offer(
        self,
        req,
        *,
        out_ready: int = 1,
        flush=None,
        max_cycles: int = 1000,
        check_id: str | None = None,
    ) -> CycleResult:
        """Hold valid and request fields until accepted or cancelled by flush/reset."""
        request = req if isinstance(req, Request) else Request(**req)
        for _ in range(max_cycles):
            result = await self.cycle(
                in_valid=1,
                req=request,
                out_ready=out_ready,
                flush=flush,
                check_id=check_id,
            )
            if result.accepted or result.flush_active or result.reset_active:
                return result
        raise TimeoutError(
            f"request {request} was not accepted within {max_cycles} cycles"
        )

    async def receive(
        self,
        *,
        max_cycles: int = 1000,
        in_valid: int = 0,
        req=None,
        check_id: str | None = None,
    ) -> CycleResult:
        """Offer target ready and wait for the next delivery event."""
        for _ in range(max_cycles):
            result = await self.cycle(
                in_valid=in_valid, req=req, out_ready=1, check_id=check_id
            )
            if result.delivered:
                return result
        raise TimeoutError(f"no delivery within {max_cycles} cycles")

    async def backpressure(
        self,
        cycles: int,
        *,
        in_valid: int = 0,
        req=None,
        check_id: str | None = None,
    ):
        """Hold target ready low for the requested number of cycles."""
        results = []
        for _ in range(cycles):
            results.append(
                await self.cycle(
                    in_valid=in_valid,
                    req=req,
                    out_ready=0,
                    check_id=check_id,
                )
            )
        return results

    async def drain(self, *, max_cycles: int = 1000, check_id: str | None = None):
        """Deliver all accepted entries with target ready; no new requests."""
        results = []
        for _ in range(max_cycles):
            if len(self.model) == 0:
                return results
            results.append(
                await self.cycle(in_valid=0, req=None, out_ready=1, check_id=check_id)
            )
        if len(self.model) != 0:
            raise TimeoutError(
                f"{len(self.model)} entries remain after {max_cycles} drain cycles"
            )
        return results

    async def finish(self, *, timeout_cycles: int = 0, observe_cycles: int = 0):
        """Verify all obligations are settled; never auto-reset or auto-deliver."""
        if len(self.model) != 0:
            raise AssertionError(
                f"finish called with {len(self.model)} outstanding accepted requests; "
                "drain them explicitly or fix the comparison failure"
            )
        for _ in range(observe_cycles):
            await self.cycle(in_valid=0, req=None, out_ready=1)
        if len(self.model) != 0:
            raise AssertionError(
                f"{len(self.model)} unexpected entries appeared during observe cycles"
            )
