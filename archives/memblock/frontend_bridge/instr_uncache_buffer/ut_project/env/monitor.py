"""Single per-cycle snapshot monitor for InstrUncacheBuffer.

All four channels and the global clock/reset are sampled synchronously at the
same `DriveStable(clock)` event (the stable values just before the rising
edge that commits them).  The capture first takes every channel snapshot into
an immutable `CycleSnapshot`, then hands that single snapshot to the
independent checker which updates state, compares outputs and samples coverage
in one consumption path.  A monitor never drives pins and never reads live DUT
state outside the capture callback.
"""

from dataclasses import dataclass

from toffee import DriveStable, Monitor, SamplingMonitor


def _value(node) -> int:
    value = getattr(node, "value", node)
    x_mask = getattr(node, "x_mask", 0)
    if x_mask:
        raise AssertionError(f"sampled signal contains X/Z bits (x_mask={x_mask:#x})")
    return int(value)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable pre-rising-edge snapshot of every related channel."""

    tick: int
    phase: str
    reset: int
    a_in_ready: int
    a_in_valid: int
    a_in_address: int
    a_in_nc: int
    a_in_mm: int
    a_out_ready: int
    a_out_valid: int
    a_out_param: int
    a_out_address: int
    a_out_nc: int
    a_out_mm: int
    a_out_corrupt: int
    d_in_ready: int
    d_in_valid: int
    d_in_opcode: int
    d_in_param: int
    d_in_size: int
    d_in_source: int
    d_in_sink: int
    d_in_denied: int
    d_in_data: int
    d_in_corrupt: int
    d_out_valid: int
    d_out_source: int
    d_out_denied: int
    d_out_data: int
    d_out_corrupt: int

    @property
    def a_in_fire(self) -> bool:
        return bool(self.a_in_valid and self.a_in_ready)

    @property
    def a_out_fire(self) -> bool:
        return bool(self.a_out_valid and self.a_out_ready)

    @property
    def d_in_fire(self) -> bool:
        return bool(self.d_in_valid and self.d_in_ready)

    @property
    def d_out_fire(self) -> bool:
        # No auto_in_d_ready exists: each valid cycle is an implicit delivery.
        return bool(self.d_out_valid)


class CycleMonitor(Monitor):
    """Toffee SamplingMonitor wrapper capturing all channels on one edge."""

    def __init__(self, clock, ports, checker, *, capacity: int = 256):
        self.clock = clock
        self.ports = ports
        self.checker = checker
        self.sampling_monitor = SamplingMonitor(
            trigger=DriveStable(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> CycleSnapshot:
        # First capture every related channel at this same DriveStable event.
        global_value = self.ports.global_.sample()
        a_in = self.ports.a_in.sample()
        a_out = self.ports.a_out.sample()
        d_in = self.ports.d_in.sample()
        d_out = self.ports.d_out.sample()
        phase = getattr(event.phase, "name", str(event.phase))
        snapshot = CycleSnapshot(
            tick=int(event.tick),
            phase=str(phase),
            reset=_value(global_value.reset),
            a_in_ready=_value(a_in.ready),
            a_in_valid=_value(a_in.valid),
            a_in_address=_value(a_in.bits.address),
            a_in_nc=_value(a_in.bits.user_memPageType_NC),
            a_in_mm=_value(a_in.bits.user_memBackType_MM),
            a_out_ready=_value(a_out.ready),
            a_out_valid=_value(a_out.valid),
            a_out_param=_value(a_out.bits.param),
            a_out_address=_value(a_out.bits.address),
            a_out_nc=_value(a_out.bits.user_memPageType_NC),
            a_out_mm=_value(a_out.bits.user_memBackType_MM),
            a_out_corrupt=_value(a_out.bits.corrupt),
            d_in_ready=_value(d_in.ready),
            d_in_valid=_value(d_in.valid),
            d_in_opcode=_value(d_in.bits.opcode),
            d_in_param=_value(d_in.bits.param),
            d_in_size=_value(d_in.bits.size),
            d_in_source=_value(d_in.bits.source),
            d_in_sink=_value(d_in.bits.sink),
            d_in_denied=_value(d_in.bits.denied),
            d_in_data=_value(d_in.bits.data),
            d_in_corrupt=_value(d_in.bits.corrupt),
            d_out_valid=_value(d_out.valid),
            d_out_source=_value(d_out.bits.source),
            d_out_denied=_value(d_out.bits.denied),
            d_out_data=_value(d_out.bits.data),
            d_out_corrupt=_value(d_out.bits.corrupt),
        )
        # Only after the complete immutable snapshot exists, update independent
        # state, compare and sample coverage through the single checker path.
        self.checker.process(snapshot)
        return snapshot

    def start(self, execution):
        self.sampling_monitor.start(execution)
        return self

    async def recv(self):
        return await self.sampling_monitor.recv()

    async def aclose(self):
        await self.sampling_monitor.aclose()
