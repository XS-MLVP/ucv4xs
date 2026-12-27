"""Transaction API for CK-SIDE-SAMPLE on the registered native L2Top DUT."""

from toffee import Agent

from contextlib import asynccontextmanager

from toffee import Execution, FallingEdge

from suites.cache.l2.testbenches.l2top.checker import ColdLedger, IrqChecker
from suites.cache.l2.testbenches.l2top.coverage import COLD_COVERAGE, COLD_GROUP, IrqWindow, L2TopCoverage
from suites.cache.l2.testbenches.l2top.transactions import ICacheGet, IrqLevels

from .backend import L2TopClockBackend
from .bundle import ColdBundle, IrqBundle
from .driver import ColdDriver, IrqDriver
from .monitor import ColdMonitor, IrqMonitor


class L2TopEnv:
    def __init__(self, dut, *, capture=True):
        self.dut = dut
        self.coverage = L2TopCoverage(capture=capture)
        self._bundle = IrqBundle(dut)
        self._capture = capture
        self._cold_started = False

    async def cold_get(self, request: ICacheGet, *, d_stalls_per_beat: int = 0):
        """One RN0 request, optionally holding each offered D beat before consuming it."""
        if not isinstance(request, ICacheGet) or self._cold_started:
            raise ValueError("requires one admitted ICacheGet per fresh fixture")
        if not isinstance(d_stalls_per_beat, int) or d_stalls_per_beat < 0:
            raise ValueError("D stall count must be a nonnegative integer")
        self._cold_started = True
        bundle = ColdBundle(self.dut)
        group = COLD_COVERAGE.instantiate(COLD_GROUP, capture=self._capture)
        ledger = ColdLedger(request, group)
        backend = L2TopClockBackend(self.dut.GetXClock())
        try:
            driver = ColdDriver(bundle.inputs)
            monitor = ColdMonitor(bundle, self.dut.clock)
            async with Execution(backend, agents=[Agent("l2top", driver=driver, monitors={"rising": monitor.rising})]):
                previous = {}
                credited = False
                for cycle in range(1, 2049):
                    if int(self.dut.clock.value):
                        await FallingEdge(self.dut.clock)
                    tx_up = previous.get("tx_linkactivereq") and previous.get("tx_linkactiveack")
                    credit = bool(tx_up and not credited)
                    credited |= credit
                    offer = cycle >= 1056 and ledger.accepted is None
                    if offer:
                        assert credited and previous["rx_linkactiveack"] and previous["syscoack"]
                    # Fixed peer service delay, with pending one cycle ahead of valid.
                    offset = cycle - ledger.req if ledger.req else 0
                    if offset == 122:
                        assert ledger.rx_credits >= 2, "peer needs two prior DAT credits"
                    dat = ledger.peer_dat(offset - 123) if offset in (123, 124) else None
                    # Keep ready asserted until the final DAT input is driven.
                    d_ready = offset < 124 or ledger.ready_for_d(d_stalls_per_beat)
                    sent = await driver.send(request, offer, previous, credit,
                                             offset in (122, 123), dat, d_ready=d_ready)
                    previous = await monitor.sample(cycle)
                    ledger.observe(cycle, previous, sent)
                    if ledger.completed and cycle == ledger.completed + 12:
                        break
                return ledger.finish(cycle)
        finally:
            backend.close()

    def irq_level(self, lane: str):
        """Open a single-lane history and require its checked clear on normal exit."""
        return self._irq_session(self.coverage.start_irq_level(lane))

    def irq_overlap(self, pair: str):
        """Open a registered two-lane history with ordered assertion and release."""
        return self._irq_session(self.coverage.start_irq_overlap(pair))

    @asynccontextmanager
    async def _irq_session(self, history):
        with self._bundle.claim_inputs("l2top IRQ driver") as pins:
            clock = self.dut.GetXClock()
            backend = L2TopClockBackend(clock)
            try:
                driver = IrqDriver(pins, clock)
                monitor = IrqMonitor(self._bundle, self.dut.clock)
                async with Execution(backend, agents=[Agent("l2top", driver=driver, monitors={"rising": monitor.rising})]):
                    agent = IrqAgent(driver, monitor, IrqChecker(), history)
                    try:
                        yield agent
                        # Preserve the body's original error on failed comparisons.
                        if not agent.finished:
                            agent.finish()
                    finally:
                        agent._active = False
            finally:
                backend.close()


class IrqAgent:
    """Offer, observe, compare and explicitly finish one directed IRQ history."""

    def __init__(self, driver, monitor, checker, history):
        self._driver = driver
        self._monitor = monitor
        self._checker = checker
        self._history = history
        self._levels = None
        self._active = True
        self._finished = False

    @property
    def finished(self):
        """Whether the complete transaction history has passed finish()."""
        return self._finished

    def _require_active(self):
        if not self._active:
            raise RuntimeError("IRQ history is closed and no longer owns the driver")

    def _require_open(self):
        self._require_active()
        if self._finished:
            raise RuntimeError("IRQ transaction is already finished")

    async def drive(self, phase: str, levels: IrqLevels) -> IrqWindow:
        """Offer a legal command and return its accepted, checked response.

        ``levels`` is the request. The driver returns only after the seven
        input levels settle in one half-tick; there is no ready signal on this
        sideband, so ``accepted`` records that settled input contract. The
        returned window is the same-settle response, including actual sampled
        widths, and ``completed`` becomes true after the independent comparison.
        """
        self._require_open()
        if not isinstance(levels, IrqLevels):
            raise TypeError("IRQ drive requires IrqLevels")
        self._history.validate_command(phase, levels.asserted, hold=False)
        self._monitor.drive_edge = self._monitor.edge
        await self._driver.send(levels)
        self._levels = levels
        window = self._monitor.capture()
        return self._checker.check_window(self._history, phase, window, levels)

    async def hold(self, phase: str) -> IrqWindow:
        """Keep the accepted command and return the checked next-edge window."""
        self._require_open()
        if self._levels is None:
            raise RuntimeError("drive IRQ levels before holding them")
        self._history.validate_command(phase, self._levels.asserted, hold=True)
        window = await self._monitor.hold_one_edge()
        return self._checker.check_window(
            self._history, phase, window, self._levels,
        )

    def finish(self):
        """Close the history only after every required response was compared."""
        self._require_active()
        if self._finished:
            raise RuntimeError("IRQ transaction is already finished")
        self._history.finish()
        self._finished = True



def current_inputs(changes, inputs):
    """Verify the old pin domain, then translate only inactive legacy sources."""
    removed = {
        f"io_beu_errors_{source}_ecc_error_{field}"
        for source in ("icache", "dcache", "uncache") for field in ("valid", "bits")
    }
    added = {
        f"io_reri_errors_source_{index}_{field}"
        for index in (0, 1, 3)
        for field in ("valid", "bits_errorPaddr", "bits_severity", "bits_errorSource")
    }
    old = set(changes[0])
    if old == set(inputs):
        # Some drivers construct a full reset vector from this live DUT.
        assert len(old) == 227 and added <= old and old.isdisjoint(removed)
        return changes
    assert len(old) == 221 and old - set(inputs) == removed
    assert set(inputs) - old == added
    result = {}
    for edge, values in changes.items():
        assert set(values) <= old
        for key in removed.intersection(values):
            if key.endswith("_valid") and values[key]:
                raise ValueError(f"active legacy report at {edge} requires a RERI scenario")
        result[edge] = {name: value for name, value in values.items() if name not in removed}
    result[0].update(dict.fromkeys(added, 0))
    assert result[0].keys() == inputs.keys()
    return result


def replay_public_inputs(dut, changes, edge_count, observe, *, drive=None):
    """Apply public inputs and observe settled pre-edge pins."""
    port = dut.GetXPort()
    pins = {key: port.Get(key) for key in port.GetKeys()}
    inputs = {key: pin for key, pin in pins.items() if key != "clock" and pin.IsInIO()}
    changes = current_inputs(changes, inputs)
    assert changes[0]["reset"] == 1 and min(changes) == 0 and max(changes) < edge_count

    def read(pin_name):
        return int(pins[pin_name].value)

    for edge in range(edge_count):
        for key, value in changes.get(edge, {}).items():
            inputs[key].ImmSet(value)
        if drive is not None:
            for key, value in drive(edge, read).items():
                inputs[key].ImmSet(value)
        dut.RefreshComb()
        if not read("reset"):
            observe(edge, read)
        dut.Step(1)
