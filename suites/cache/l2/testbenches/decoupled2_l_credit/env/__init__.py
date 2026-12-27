"""Strict bundle for the generated decoupled2_l_credit wrapper.

The port table is the DUT-local boundary. Scalar XData declarations use a
constructor width of 0 in the generated wrapper, while their effective
hardware width is one bit.
"""

from asyncio import timeout
from dataclasses import dataclass
from types import MappingProxyType, SimpleNamespace
from typing import Mapping

from toffee import Bundle, SignalDriver, XCommClockBackend


@dataclass(frozen=True)
class Port:
    name: str
    direction: str
    width: int
    wrapper_width: int


_PORTS = (
    Port("clock", "input", 1, 0),
    Port("reset", "input", 1, 0),
    Port("io_in_ready", "output", 1, 0),
    Port("io_in_valid", "input", 1, 0),
    Port("io_in_bits_qos", "input", 4, 4),
    Port("io_in_bits_tgtID", "input", 11, 11),
    Port("io_in_bits_srcID", "input", 11, 11),
    Port("io_in_bits_txnID", "input", 12, 12),
    Port("io_in_bits_returnNID", "input", 11, 11),
    Port("io_in_bits_stashNIDValid", "input", 1, 0),
    Port("io_in_bits_returnTxnID", "input", 12, 12),
    Port("io_in_bits_opcode", "input", 7, 7),
    Port("io_in_bits_size", "input", 3, 3),
    Port("io_in_bits_addr", "input", 48, 48),
    Port("io_in_bits_ns", "input", 1, 0),
    Port("io_in_bits_likelyshared", "input", 1, 0),
    Port("io_in_bits_allowRetry", "input", 1, 0),
    Port("io_in_bits_order", "input", 2, 2),
    Port("io_in_bits_pCrdType", "input", 4, 4),
    Port("io_in_bits_memAttr_allocate", "input", 1, 0),
    Port("io_in_bits_memAttr_cacheable", "input", 1, 0),
    Port("io_in_bits_memAttr_device", "input", 1, 0),
    Port("io_in_bits_memAttr_ewa", "input", 1, 0),
    Port("io_in_bits_snpAttr", "input", 1, 0),
    Port("io_in_bits_lpIDWithPadding", "input", 8, 8),
    Port("io_in_bits_snoopMe", "input", 1, 0),
    Port("io_in_bits_expCompAck", "input", 1, 0),
    Port("io_in_bits_tagOp", "input", 2, 2),
    Port("io_in_bits_traceTag", "input", 1, 0),
    Port("io_in_bits_mpam_perfMonGroup", "input", 1, 0),
    Port("io_in_bits_mpam_partID", "input", 9, 9),
    Port("io_in_bits_mpam_mpamNS", "input", 1, 0),
    Port("io_in_bits_rsvdc", "input", 4, 4),
    Port("io_out_flitpend", "output", 1, 0),
    Port("io_out_flitv", "output", 1, 0),
    Port("io_out_flit", "output", 162, 162),
    Port("io_out_lcrdv", "input", 1, 0),
    Port("io_state_state", "input", 2, 2),
)

PORTS: Mapping[str, Port] = MappingProxyType({port.name: port for port in _PORTS})
PORT_OWNERS: Mapping[str, str] = MappingProxyType(
    {
        port.name: (
            "execution" if port.name == "clock"
            else "input-driver" if port.direction == "input"
            else "monitor"
        )
        for port in _PORTS
    }
)


class CreditBundle:
    """Bind and validate the generated native leaves before creating drivers."""

    def __init__(self, dut):
        missing = [name for name in PORTS if not hasattr(dut, name)]
        if missing:
            raise ValueError(f"generated DUT wrapper is missing ports: {missing}")

        self.ports = Bundle.bind(dut, {name: name for name in PORTS}, path="credit")
        for name, port in PORTS.items():
            signal = self.ports[name]
            native_width = signal.W()
            if native_width != port.wrapper_width:
                raise ValueError(
                    f"{name} width mismatch: XData W()={native_width}, "
                    f"expected {port.wrapper_width} for {port.width} RTL bits"
                )
            expected_direction = signal.In if port.direction == "input" else signal.Out
            if signal.mIOType != expected_direction:
                raise ValueError(f"{name} direction mismatch: expected {port.direction}")


class CreditInputDriver(SignalDriver):
    """Claim every non-clock input through Toffee's Execution driver registry."""

    def __init__(self, bundle: CreditBundle):
        self.inputs = Bundle(
            {name: bundle.ports[name] for name, owner in PORT_OWNERS.items()
             if owner == "input-driver"},
            path="credit_inputs",
        )
        super().__init__(self.inputs.values(), name="credit-input-driver")

    async def send(self, levels: Mapping[str, int]) -> None:
        """Apply owned levels immediately at the current simulation time."""
        self._claim()
        for name, value in levels.items():
            signal = self.inputs[name]
            signal.AsImmWrite()
            signal.value = value



class CreditClockBackend(XCommClockBackend):
    """Bridge the generated SWIG vector without invoking its iterator."""

    def _convert_native_result(self, result):
        # With the embedded XComm 2.0.2 wrapper, native iterator exhaustion
        # aborts the process. Indexed access preserves every hit and its order.
        hits = result.hits
        indexed_result = SimpleNamespace(
            advanced_ticks=result.advanced_ticks,
            stopped_phase=result.stopped_phase,
            stop_reason=result.stop_reason,
            IsPhaseBarrier=result.IsPhaseBarrier,
            hits=tuple(hits[index] for index in range(len(hits))),
        )
        return super()._convert_native_result(indexed_result)


class CreditAgent:
    """Advance only through Execution triggers and compare every observed window.

    Call ``set_reset`` and ``cycle`` serially inside the context.  ``cycle``
    applies one complete input plan and advances exactly one rising edge; it
    never writes physical pins from tests and never adds Steps inside
    Execution.  The returned ``Observation`` separates an issued/offered
    request, pre-edge acceptance, and same-edge local flit registration.
    Completion is recorded by the checker only after the full flit comparison.
    This leaf has no response channel: remote acceptance and completion remain
    OPEN and are never inferred from a local ``flitv``.  ``finish`` reconciles
    the local UID obligations over the windows explicitly executed by the
    caller without driving another edge.
    """

    def __init__(self, dut, *, capture: bool = True):
        from toffee import Agent, Execution, RisingEdge, SamplingMonitor

        from suites.cache.l2.testbenches.decoupled2_l_credit.checker import CreditChecker
        from suites.cache.l2.testbenches.decoupled2_l_credit.coverage import CreditCoverage
        from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus

        self._bundle = CreditBundle(dut)
        self._driver = CreditInputDriver(self._bundle)
        self._checker = CreditChecker()
        self._coverage = CreditCoverage(capture=capture)
        self._monitor = SamplingMonitor(
            RisingEdge(self._bundle.ports["clock"]), capture=self._snapshot,
        )
        self._backend = CreditClockBackend(dut.GetXClock())
        self._execution = Execution(
            self._backend, agents=[Agent("decoupled2_l_credit", driver=self._driver, monitors={"sample": self._monitor})],
        )
        self._stimulus = CycleStimulus()
        self._reset = False
        self._edge = 0
        self._observed_reset = False
        self._finished = False
        self._active = False

    async def __aenter__(self):
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._backend.close()
            raise
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            return await self._execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._active = False
            self._backend.close()

    def _snapshot(self, _event=None):
        from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import REQUEST_FIELDS, PortSnapshot

        pins = self._bundle.ports
        valid = bool(pins["io_in_valid"].value)
        fields = (
            tuple(int(pins[f"io_in_bits_{name}"].value) for name, _ in REQUEST_FIELDS)
            if valid else ()
        )
        return PortSnapshot(
            reset=bool(pins["reset"].value),
            state=int(pins["io_state_state"].value),
            valid=valid,
            ready=bool(pins["io_in_ready"].value),
            lcrdv=bool(pins["io_out_lcrdv"].value),
            flitpend=bool(pins["io_out_flitpend"].value),
            flitv=bool(pins["io_out_flitv"].value),
            flit=int(pins["io_out_flit"].value),
            fields=fields,
        )

    def _record(self, phase, before, after, expected):
        from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import Observation

        request = self._stimulus.request
        actual = Observation(phase, self._edge, before, after, request.uid if request else None)
        self._coverage.consume(
            actual,
            lambda observed: self._checker.compare(
                observed, self._stimulus, expected, reset=self._reset,
            ),
        )
        return actual

    def _require_active(self):
        if not self._active or self._finished:
            raise RuntimeError("an open CreditAgent context is required")

    async def sample_idle_before_reset(self):
        """Observe an idle startup edge before the explicit reset plan begins."""
        self._require_active()
        if self._observed_reset:
            raise RuntimeError("sample startup before the first reset")
        await self._driver.send({
            "reset": 0, "io_state_state": 0, "io_out_lcrdv": 0, "io_in_valid": 0,
        })
        async with timeout(5):
            transfer = await self._monitor.recv()
        return transfer.value

    async def set_reset(self, asserted, *, expected):
        """Observe an asynchronous reset transition without advancing the clock."""
        from toffee import CombStable

        from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import WindowExpectation

        self._require_active()
        if not isinstance(expected, WindowExpectation):
            raise TypeError("expected must be a WindowExpectation")
        if type(asserted) is not bool or asserted == self._reset:
            raise ValueError("request a boolean reset transition")
        await CombStable()
        before = self._snapshot()
        await self._driver.send({"reset": int(asserted)})
        await CombStable()
        self._reset = asserted
        actual = self._record("assert" if asserted else "release", before, self._snapshot(), expected)
        self._observed_reset = True
        return actual

    async def cycle(self, stimulus, *, expected):
        """Apply one input plan and compare the first following rising edge.

        The return value distinguishes the observed offer, pre-edge
        acceptance, and post-edge local flit registration.  A returned local
        registration is not a downstream response or remote completion.
        """
        from toffee import CombStable

        from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import REQUEST_FIELDS, CycleStimulus, WindowExpectation

        self._require_active()
        if not self._observed_reset:
            raise RuntimeError("begin with an observed reset")
        if not isinstance(stimulus, CycleStimulus):
            raise TypeError("stimulus must be a CycleStimulus")
        if not isinstance(expected, WindowExpectation):
            raise TypeError("expected must be a WindowExpectation")
        self._checker.validate_offer(stimulus.request, reset=self._reset)
        levels = {
            "io_state_state": stimulus.state,
            "io_out_lcrdv": int(stimulus.credit),
            "io_in_valid": int(stimulus.request is not None),
        }
        if stimulus.request is not None:
            levels.update(
                (f"io_in_bits_{name}", value)
                for (name, _), value in zip(REQUEST_FIELDS, stimulus.request.fields, strict=True)
            )
        await self._driver.send(levels)
        await CombStable()
        before = self._snapshot()
        async with timeout(5):
            transfer = await self._monitor.recv()
        self._edge += 1
        self._stimulus = stimulus
        return self._record("edge", before, transfer.value, expected)

    def finish(self):
        """Reconcile local UID completion without driving, waiting, or resetting."""
        self._require_active()
        if not self._observed_reset:
            raise RuntimeError("begin with an observed reset")
        ledger = self._checker.finish()
        self._finished = True
        return ledger

    def coverage_reports(self):
        return self._coverage.reports()
