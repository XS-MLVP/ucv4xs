"""Snapshot the real port boundary and qualified read-only internal exports."""

from toffee import RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import QueueObservation, Snapshot
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FLIT_WIDTH, OPCODE_INDEX, OUTPUT_FIELDS


_TOP = "LCredit2DecoupledDut_top.LCredit2Decoupled."
_INTERNALS = {
    # The parent alias is optimized out; this is the same connected RTL net.
    "count": ("queue.io_count", 3),
    "inflight": ("lcreditInflight", 3),
    "pool": ("lcreditPool", 3),
    "accept": ("accept", 1),
    "request": ("queue.io_enq_valid", 1),
    "write": ("queue.ram_ext.W0_en", 1),
    "read": ("queue.do_deq", 1),
    "head_valid": ("queue.io_deq_valid", 1),
    "write_address": ("queue.ram_ext.W0_addr", 2),
    "read_address": ("queue.ram_ext.R0_addr", 2),
    "write_data": ("queue.ram_ext.W0_data", FLIT_WIDTH),
}


class CreditMonitor:
    """Capture a settled pre-edge image and an SDK-monitored rising image."""

    def __init__(self, dut, bundle):
        self._bundle = bundle
        self._clock = dut.GetXClock()
        exports = set(dut.GetInternalSignalList())
        self._internal = {}
        for field, (suffix, width) in _INTERNALS.items():
            name = _TOP + suffix
            if name not in exports:
                continue
            pin = dut.GetInternalSignal(name)
            if pin is None or max(1, pin.mWidth) != width:
                raise ValueError(f"native internal export {name} needs width {width}")
            self._internal[field] = pin
        self.missing = tuple(field for field in _INTERNALS if field not in self._internal)
        self._rising_edge = RisingEdge(dut.clock)

    async def observe_rising(self, execution):
        """Arm one native observation while a transaction requests an edge.

        A persistent rising-edge subscription also requests simulated time.
        Close this subscription before returning to a no-edge control update.
        """
        monitor = SamplingMonitor(self._rising_edge, capture=self._capture_edge)
        try:
            monitor.start(execution)
            return (await monitor.recv()).value
        finally:
            await monitor.aclose()

    def _capture_edge(self, _event):
        return self.capture()

    def capture(self) -> Snapshot:
        read = self._bundle.read
        valid = bool(read("io_out_valid"))
        fields = tuple(read(f"io_out_bits_{name}") for name in OUTPUT_FIELDS) if valid else None
        return Snapshot(
            reset=bool(read("reset")),
            link_state=read("io_state_state"),
            flit_valid=bool(read("io_in_flitv")),
            ready=bool(read("io_out_ready")),
            valid=valid,
            grant=bool(read("io_in_lcrdv")),
            reclaim=bool(read("io_reclaimLCredit")),
            fields=fields,
            raw_opcode=read("io_out_bits_opcode") if fields is None else fields[OPCODE_INDEX],
            queue=QueueObservation(**{
                name: int(pin.value) for name, pin in self._internal.items()
            }),
            flit_word=read("io_in_flit"),
            tick=self._clock.GetHalfTick(),
            clock=read("clock"),
        )
