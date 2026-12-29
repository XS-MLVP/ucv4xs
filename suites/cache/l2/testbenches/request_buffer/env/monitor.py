"""Single consumer samples both channels before changing the ledger."""

from dataclasses import dataclass
from types import MappingProxyType
from collections.abc import Mapping

from toffee import CombStable, FallingEdge


@dataclass(frozen=True)
class Frame:
    cycle: int
    tick: int
    pins: Mapping[str, int]
    settled: Mapping[str, int]
    internal_before: Mapping[str, int] | None = None
    internal_after: Mapping[str, int] | None = None

    @property
    def target_presented_after(self):
        return bool(self.settled["io_out_valid"])


SLOT_WIDTHS = {
    "valid": 1, "rdy": 1, "task_set": 10, "task_tag": 30, "task_opcode": 4,
    "task_sourceId": 8, "waitMP": 4, "waitMS": 16,
}
INTERNAL_WIDTHS = {
    **{f"buffer_{index}_{name}": width for index in range(4)
       for name, width in SLOT_WIDTHS.items()},
    "_chosenQ_io_deq_valid": 1,
    "_chosenQ_io_deq_bits_idOH": 4,
    "_chosenQ_io_enq_ready": 1,
    "_issueArb_io_out_valid": 1,
    "_issueArb_io_chosenOH": 4,
    "chosenQ_io_deq_ready": 1,
    "pfThrottleByMSHR": 1,
    "canFlow_sameSet_s3_REG": 1,
}


# Use the same net at the queue or arbiter boundary if the generated build
# exports the child port instead of the parent wire.
INTERNAL_ALIASES = {
    "_chosenQ_io_deq_valid": ("chosenQ.io_deq_valid", "chosenQ.maybe_full"),
    "_chosenQ_io_deq_bits_idOH": ("chosenQ.io_deq_bits_idOH",),
    "_chosenQ_io_enq_ready": ("chosenQ.io_enq_ready", "issueArb.io_out_ready"),
    "_issueArb_io_out_valid": ("chosenQ.io_enq_valid", "issueArb.io_out_valid"),
    "_issueArb_io_chosenOH": ("chosenQ.io_enq_bits_idOH", "issueArb.io_chosenOH"),
    "chosenQ_io_deq_ready": ("chosenQ.io_deq_ready",),
}


class InternalSampler:
    """Read named native signals under the real exported RequestBuffer instance."""

    def __init__(self, dut):
        self._signals = {}
        names = tuple(dut.GetInternalSignalList())
        for signal, width in INTERNAL_WIDTHS.items():
            for alias in (signal, *INTERNAL_ALIASES.get(signal, ())):
                suffix = f"RequestBuffer.{alias}"
                matches = [name for name in names if name == suffix or name.endswith("." + suffix)]
                if len(matches) != 1:
                    continue
                pin = dut.GetInternalSignal(matches[0])
                if pin is not None and max(1, pin.W()) == width:
                    self._signals[signal] = pin
                    break

    def snapshot(self):
        return MappingProxyType({name: int(pin.value) for name, pin in self._signals.items()})


class Monitor:
    def __init__(self, bundle, dut):
        self.bundle = bundle
        self.clock = dut.clock
        self.internal = InternalSampler(dut)
        self.cycle = 0

    def capture(self):
        return MappingProxyType(dict(self.bundle.snapshot()))

    async def before_low_reset(self):
        if self.capture()["clock"] != 0:
            await FallingEdge(self.clock)
        return self.low_phase_snapshot()

    def low_phase_snapshot(self):
        if self.capture()["clock"] != 0:
            raise AssertionError("reset assertion snapshot taken outside the low phase")
        return self.internal.snapshot()

    def capture_settled(self, event):
        # SamplingMonitor invokes capture with the native rising-edge event.
        settled = self.capture()
        if settled["clock"] != 1:
            raise AssertionError("rising-edge snapshot taken with clock low")
        return event.tick, settled, self.internal.snapshot()

    async def sample(self, driven, *, low_reset=False):
        # Inputs were written immediately. Evaluate the stable handshake window
        # without stepping, then let Execution deliver the next rising edge.
        await CombStable()
        before = self.capture()
        for name, value in driven.items():
            if before[name] != value:
                raise AssertionError(f"drive mismatch {name}")
        internal_before = self.low_phase_snapshot() if low_reset else self.internal.snapshot()
        transfer = await self.stream.recv()
        tick, settled, internal_after = transfer.value
        self.cycle += 1
        return Frame(self.cycle, tick, before, settled, internal_before, internal_after)
