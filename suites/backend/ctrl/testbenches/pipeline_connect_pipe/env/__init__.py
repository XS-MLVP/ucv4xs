"""Environment bound to the real native PipelineConnectPipe DUT instance."""

from collections import namedtuple

from toffee import Execution, XCommClockBackend

import suites.backend.ctrl.testbenches.pipeline_connect_pipe.coverage as coverage_model
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.agent import PipelineAgent
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env.bundle import PortBundle, SIGNAL_PIN_NAMES
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import PAYLOAD_NAMES


PhaseState = namedtuple("PhaseState", "out_valid out_ready in_ready fields xmask")


class PipelineConnectPipeEnvironment:
    """Own the Execution, the unique driver, the monitor and the checker."""

    def __init__(self, dut):
        self.dut = dut
        if not getattr(dut, "_uc_pipeline_clock_bound", False):
            dut.InitClock("clock")
            dut._uc_pipeline_clock_bound = True
        self.bundle = PortBundle(dut)
        self._edge_capture_enabled = False
        self.rising_state = None
        self.falling_state = None
        self._edge_capture_error = None
        dut.StepRis(self._capture_rising)
        dut.StepFal(self._capture_falling)
        self.backend = XCommClockBackend(dut.GetXClock())
        signal_pins = {name: self.bundle.control_pins[name] for name in SIGNAL_PIN_NAMES}
        self.signal_group = coverage_model.bind_signal_group(
            self.backend.clock, signal_pins
        )
        self.trace_group = coverage_model.instantiate_group("PipelineConnectPipe.trace")
        self.coverage_groups = [self.signal_group]
        self.transaction_groups = {}
        for group_def in coverage_model.GROUPS:
            if group_def.name in (
                "PipelineConnectPipe.signal",
                "PipelineConnectPipe.trace",
            ):
                continue
            self.transaction_groups[group_def.name] = coverage_model.instantiate_group(
                group_def.name
            )
        self.execution = Execution(self.backend, coverage=self.coverage_groups)
        self.agent = PipelineAgent(self.bundle, self.execution)
        self.checker = self.agent.checker
        self.driver = self.agent.driver
        self.monitor = self.agent.monitor

    def _capture_phase_state(self):
        """Read the registered output pins at a phase without a clock step."""
        fields = {}
        xmask = {}
        for name in PAYLOAD_NAMES:
            pin = getattr(self.dut, "io_out_bits_" + name)
            fields[name] = int(pin.value)
            try:
                raw = getattr(pin, "XMask", 0)
                xmask[name] = int(raw() if callable(raw) else raw)
            except Exception:  # pragma: no cover - defensive XMask access
                xmask[name] = 0
        return PhaseState(
            out_valid=int(self.dut.io_out_valid.value),
            out_ready=int(self.dut.io_out_ready.value),
            in_ready=int(self.dut.io_in_ready.value),
            fields=fields,
            xmask=xmask,
        )

    def _capture_rising(self, *args):
        if not self._edge_capture_enabled:
            return
        try:
            self.rising_state = self._capture_phase_state()
        except BaseException as exc:  # surface only when a test asks for it
            self._edge_capture_error = exc

    def _capture_falling(self, *args):
        if not self._edge_capture_enabled:
            return
        try:
            self.falling_state = self._capture_phase_state()
        except BaseException as exc:  # surface only when a test asks for it
            self._edge_capture_error = exc

    def enable_edge_capture(self):
        """Capture the registered state at every rising and falling phase."""
        self._edge_capture_enabled = True
        self.rising_state = None
        self.falling_state = None
        self._edge_capture_error = None

    def edge_states(self):
        if self._edge_capture_error is not None:
            raise self._edge_capture_error
        if self.rising_state is None or self.falling_state is None:
            raise RuntimeError(
                "edge capture did not observe both a rising and a falling phase"
            )
        return self.rising_state, self.falling_state

    async def __aenter__(self):
        await self.execution.__aenter__()
        await self.agent.initialize()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.execution.__aexit__(exc_type, exc, traceback)

    async def reset(self, cycles=2):
        return await self.agent.reset(cycles=cycles)

    async def offer(self, transaction, **kwargs):
        return await self.agent.offer(transaction, **kwargs)

    async def offer_receipt(self, transaction, **kwargs):
        """Issue a request and return the issue/accept receipt (not completion)."""
        return await self.agent.offer_receipt(transaction, **kwargs)

    async def step(self, **kwargs):
        return await self.agent.step(**kwargs)

    async def idle(self, cycles=1, **kwargs):
        return await self.agent.idle(cycles=cycles, **kwargs)

    async def receive(self, **kwargs):
        return await self.agent.receive(**kwargs)

    async def present(self, **kwargs):
        """Return the next presented ``out_valid`` transaction snapshot."""
        return await self.agent.receive(**kwargs)

    async def consume(self, **kwargs):
        return await self.agent.consume(**kwargs)

    async def flush(self, **kwargs):
        return await self.agent.flush(**kwargs)

    async def peek(self, **kwargs):
        """Sample the current pins after a combinational settle (no clock edge)."""
        return await self.agent.peek(**kwargs)

    async def assert_reset_async(self):
        """Assert reset between clock edges and sample the asynchronous clear."""
        return await self.agent.assert_reset_async()

    async def release_reset_async(self, **kwargs):
        return await self.agent.release_reset_async(**kwargs)

    def new_transaction(self, payload_class="mixed"):
        return self.agent.new_transaction(payload_class)

    def finish(self):
        return self.agent.finish()

    def status(self):
        return self.agent.status()

    def ownership(self):
        return self.bundle.ownership()


__all__ = ["PipelineConnectPipeEnvironment", "PhaseState"]
