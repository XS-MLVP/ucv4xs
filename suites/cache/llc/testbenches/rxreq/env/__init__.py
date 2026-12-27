"""Port ownership and environment entry point for the generated RXREQ leaf."""

from contextlib import asynccontextmanager
from types import MappingProxyType

from toffee import Bundle, Execution, XCommClockBackend

from ..checker import RxreqChecker


REQUEST_WIDTHS = MappingProxyType({
    "tgtID": 11, "srcID": 11, "txnID": 12, "opcode": 7, "size": 3,
    "addr": 48, "allowRetry": 1, "order": 2, "pCrdType": 4,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 1,
    "memAttr_ewa": 1, "snpAttr": 1, "expCompAck": 1,
})
TASK_WIDTHS = MappingProxyType({
    "set": 13, "bank": 2, "tag": 27, "off": 6, "size": 3, "reqID": 12,
    "tgtID": 11, "srcID": 11, "txnID": 12, "chiOpcode": 7, "pCrdType": 4,
    "expCompAck": 1, "allowRetry": 1, "order": 2, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 1, "memAttr_ewa": 1, "snpAttr": 1,
})

INPUT_WIDTHS = MappingProxyType({
    "clock": 1, "reset": 1, "io_req_valid": 1, "io_task_ready": 1,
    **{f"io_req_bits_{field}": width for field, width in REQUEST_WIDTHS.items()},
})
OUTPUT_WIDTHS = MappingProxyType({
    "io_req_ready": 1, "io_task_valid": 1,
    **{f"io_task_bits_{field}": width for field, width in TASK_WIDTHS.items()},
})


class RxreqBundle(Bundle):
    """Bind the leaf's mixed-direction flattened channels with strict shape checks."""

    def __init__(self, dut):
        if getattr(dut, "_rxreq_bundle_bound", False):
            raise ValueError("RXREQ Bundle is already bound to this DUT")
        pins = self._bind_pins(dut)
        super().__init__(pins, path="rxreq")
        self._pins = pins
        self._claims = {}
        dut._rxreq_bundle_bound = True

    @staticmethod
    def _bind_pins(dut):
        pins = {}
        seen = {}
        for direction, fields in (("input", INPUT_WIDTHS), ("output", OUTPUT_WIDTHS)):
            for name, width in fields.items():
                pin = getattr(dut, name, None)
                if pin is None:
                    raise ValueError(f"RXREQ missing {direction} pin {name}")
                # Picker encodes scalar XData widths as zero.
                native_width = pin.mWidth
                actual_width = 1 if native_width == 0 else native_width
                if actual_width != width:
                    raise ValueError(f"RXREQ {name} width {actual_width}, expected {width}")
                expected_io = pin.In if direction == "input" else pin.Out
                if pin.mIOType != expected_io:
                    raise ValueError(f"RXREQ {name} direction {pin.mIOType}, expected {direction}")
                identity = int(pin.this)
                if identity in seen:
                    raise ValueError(f"RXREQ {name} aliases {seen[identity]}")
                seen[identity] = name
                pins[name] = pin
        return pins

    def claim(self, owner, *names):
        """Reserve input pins atomically, including repeat claims by the same owner."""
        if owner is None or not names:
            raise ValueError("RXREQ claim requires an owner and input pins")
        requested = set()
        for name in names:
            if name not in INPUT_WIDTHS:
                raise ValueError(f"RXREQ {name} is not a declared input")
            if name in self._claims or name in requested:
                raise ValueError(f"RXREQ duplicate claim for {name}")
            requested.add(name)
        self._claims.update(dict.fromkeys(names, owner))

    def drive(self, owner, levels):
        """Validate all values and ownership before performing any pin writes."""
        for name, value in levels.items():
            if name == "clock" or name not in self._claims or self._claims[name] is not owner:
                raise ValueError(f"RXREQ drive without driver ownership for {name}")
            if not isinstance(value, int) or not 0 <= value < 1 << INPUT_WIDTHS[name]:
                raise ValueError(f"RXREQ {name} out of range: {value!r}")
        for name, value in levels.items():
            self._pins[name].value = value

    def sample(self, name):
        return int(self._pins[name].value)

    def immediate_inputs(self, owner):
        """Set driver-owned inputs to update before clock evaluation."""
        for name, claimant in self._claims.items():
            if claimant is owner and name != "clock":
                self._pins[name].AsImmWrite()


class _IndexedTriggerResult:
    def __init__(self, result):
        self._result = result

    @property
    def hits(self):
        native_hits = self._result.hits
        return tuple(native_hits[index] for index in range(len(native_hits)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class RxreqClockBackend(XCommClockBackend):
    """Keep SDK scheduling while avoiding the Picker SWIG iterator mismatch."""

    def _convert_native_result(self, result):
        return super()._convert_native_result(_IndexedTriggerResult(result))


@asynccontextmanager
async def open_environment(dut, *, bank: int = 0, capture: bool = True, startup_low: bool = False):
    """Attach the driver, monitor and checker to one native clock lifecycle."""
    from .agent import RxreqAgent, RxreqDriver, RxreqMonitor

    if type(bank) is not int or not 0 <= bank < 4:
        raise ValueError("RXREQ bank must be an integer from 0 through 3")
    if type(capture) is not bool:
        raise TypeError("RXREQ capture selector must be a boolean")

    clock = dut.GetXClock()
    bundle = RxreqBundle(dut)
    bundle.claim(clock, "clock")
    driver = RxreqDriver(bundle)
    monitor = RxreqMonitor(bundle)
    checker = RxreqChecker(bank=bank, capture=capture)
    if startup_low:
        # No clock advance before the two off-edge observations. The regular
        # initialization below still checks assertion and release across edges.
        from ..transactions import LeafDrive

        for asserted in (False, True):
            drive = LeafDrive(None, ready=False, reset=asserted)
            driver.drive(drive)
            dut.RefreshComb()
            checker.check_startup(monitor.capture(), drive)
    agent = RxreqAgent(dut.clock, driver, monitor, checker)
    async with Execution(RxreqClockBackend(clock)):
        await agent.initialize()
        yield agent
        # Check completion only on normal exit, preserving any primary exception.
        agent.check_completion()
