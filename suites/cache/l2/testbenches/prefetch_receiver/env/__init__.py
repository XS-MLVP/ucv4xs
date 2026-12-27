"""Bind the PrefetchReceiver's native ports at the environment boundary."""

from contextlib import asynccontextmanager
from weakref import WeakKeyDictionary

from toffee import Bundle, Driver, XEvent, XEventKind, XPhase

from ..checker import StableWindowChecker
from ..coverage import PrefetchReceiverCoverage
from ..transactions import StableWindow, WindowInputs, WindowOutputs


# Field order is the transaction order within each direction.
_INPUT_PORTS = (
    ("io_enable", 1),
    ("io_recv_addr_valid", 1),
    ("io_recv_addr_bits_addr", 64),
    ("io_recv_addr_bits_pfSource", 5),
)
_OUTPUT_PORTS = (
    ("io_req_valid", 1),
    ("io_req_bits_tag", 32),
    ("io_req_bits_set", 10),
    ("io_req_bits_pfSource", 5),
)

# Keyed by the actual fixture DUT, so a second Bundle cannot claim the same pins.
_input_claims = WeakKeyDictionary()


class PrefetchReceiverBundle(Bundle):
    """Bind the two directions of the existing Picker XPort."""

    def __init__(self, dut):
        port = dut.GetXPort()
        names = set(port.GetKeys())
        inputs = self._bind(port, names, _INPUT_PORTS, "In")
        outputs = self._bind(port, names, _OUTPUT_PORTS, "Out")
        super().__init__({"inputs": inputs, "outputs": outputs}, path="prefetch_receiver")
        self._dut = dut
        self._input_pins = tuple(inputs.values())
        self._output_pins = tuple(outputs.values())

    @staticmethod
    def _bind(port, names, fields, direction):
        pins = {}
        for name, width in fields:
            if name not in names:
                raise ValueError(f"Missing native port {name}")
            pin = port.Get(name)
            if pin is None:
                raise ValueError(f"Unbound native port {name}")
            if pin.mIOType != getattr(type(pin), direction):
                raise ValueError(f"Native port {name}: expected direction {direction}")
            # Picker encodes a scalar XData with width zero.
            actual_width = pin.W() or 1
            if actual_width != width:
                raise ValueError(f"Native port {name}: expected {width} bits, got {actual_width}")
            pins[name] = pin
        return pins

    def claim_inputs(self, owner):
        """Claim all four inputs together for one Driver."""
        if self._dut in _input_claims:
            raise RuntimeError("PrefetchReceiver input ports already claimed")
        _input_claims[self._dut] = owner
        return self._input_pins

    def release_inputs(self, owner):
        if _input_claims.get(self._dut) is not owner:
            raise RuntimeError("PrefetchReceiver input claim belongs to another owner")
        del _input_claims[self._dut]


class PrefetchReceiverDriver(Driver):
    """Own the input pins and submit the complete vector with immediate writes."""

    def __init__(self, bundle: PrefetchReceiverBundle, settle):
        self._bundle = bundle
        self._settle = settle
        self._next_event_id = 0
        self._owner = object()
        self._input_pins = bundle.claim_inputs(self._owner)
        try:
            for pin in self._input_pins:
                pin.AsImmWrite()
        except BaseException:
            bundle.release_inputs(self._owner)
            raise

    async def send(self, request: WindowInputs) -> XEvent:
        if self._input_pins is None:
            raise RuntimeError("PrefetchReceiver Driver is closed")
        event_id = self._next_event_id
        self._next_event_id += 1
        values = (request.enable, request.recv_valid, request.address, request.source)
        for pin, value in zip(self._input_pins, values, strict=True):
            pin.value = value
        # Native combinational evaluation has no elapsed clock tick.
        self._settle()
        return XEvent(event_id, 0, XPhase.COMB_STABLE, XEventKind.COMB_STABLE, source=self)

    def close(self):
        if self._input_pins is not None:
            self._bundle.release_inputs(self._owner)
            self._input_pins = None


class PrefetchReceiverMonitor:
    """Capture all channels in one immutable snapshot after native evaluation."""

    def __init__(self, bundle: PrefetchReceiverBundle):
        self._capture_pins = (*bundle._input_pins, *bundle._output_pins)

    def capture(self, index: int) -> StableWindow:
        values = tuple(pin.value for pin in self._capture_pins)
        for pin, (name, _) in zip(self._capture_pins, (*_INPUT_PORTS, *_OUTPUT_PORTS), strict=True):
            if pin.XMask():
                raise AssertionError(f"Window {index} has an unknown value on native port {name}")
        return StableWindow(index, *values[:4], WindowOutputs(*values[4:]))


class PrefetchReceiverAgent:
    """Submit, settle and compare one complete window through a single consumer."""

    def __init__(self, dut, *, capture: bool = True):
        bundle = PrefetchReceiverBundle(dut)
        self._checker = StableWindowChecker()
        self._coverage = PrefetchReceiverCoverage(capture=capture)
        self._next_index = 0
        self._running = False
        self._closed = False
        self._monitor = PrefetchReceiverMonitor(bundle)
        self._driver = PrefetchReceiverDriver(bundle, dut.RefreshComb)

    async def check_window(self, request: WindowInputs, *, expected: WindowOutputs) -> StableWindow:
        """Drive one leaf vector and return its first stable, checked snapshot.

        Supply all four expected values before calling, including payload for
        a low-valid window. A successful return closes this API obligation.
        """
        if not isinstance(request, WindowInputs):
            raise TypeError("request must be WindowInputs with all four fields")
        if not isinstance(expected, WindowOutputs):
            raise TypeError("expected must be WindowOutputs with all four fields")
        request.validate()
        expected.validate_expected()

        if not self._running:
            raise RuntimeError("PrefetchReceiver Agent is not running")
        index = self._next_index
        self._next_index += 1
        # RefreshComb is the sole advancement operation. There is no suspension
        # between committing inputs and capturing/checking the stable window.
        event = await self._driver.send(request)
        window = self._monitor.capture(event.event_id)
        self._checker.check(index, request, expected, window)
        self._coverage.sample_checked_window(window, expected=expected)
        return window

    def coverage_report(self) -> dict:
        return self._coverage.report()

    @asynccontextmanager
    async def run(self):
        """Own the Driver claim and checker for one fixture lifetime.

        Picker's direct RefreshComb replaces Execution's CombStable scheduling:
        this native package aborts in the SDK's native hit-result conversion.
        The synchronous Monitor completes in that same call, with no queue.
        """
        if self._closed:
            raise RuntimeError("PrefetchReceiver Agent is closed; create a new Agent")
        if self._running:
            raise RuntimeError("PrefetchReceiver Agent is already running")
        self._running = True
        try:
            yield self
        finally:
            self._running = False
            self._closed = True
            try:
                self._driver.close()
            finally:
                await self._checker.close()
