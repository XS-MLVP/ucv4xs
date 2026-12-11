"""Observe exported channels and optional read-only state in the same windows."""

from toffee import CombStable, FallingEdge, RisingEdge, SamplingMonitor

from ..coverage.snapshot import Edge, Slot2Observation


class Slot2Observer:
    """Bind the approved SinkC registers once through Picker MEM_DIRECT."""

    _FIELDS = (
        ("dataBuf_2_0", 256), ("dataBuf_2_1", 256),
        ("beatValids_2_0", 1), ("beatValids_2_1", 1),
        ("taskValids_2", 1), ("REG_1_0", 1), ("REG_2", 2),
    )

    def __init__(self, dut):
        if not dut.dut.GetXSignalCFGBasePtr():
            raise RuntimeError("SinkC slot 2 observer requires Picker MEM_DIRECT metadata")
        names = tuple(dut.GetInternalSignalList(use_vpi=False))
        handles = []
        for field, width in self._FIELDS:
            matches = [name for name in names
                       if name == f"SinkC.{field}" or name.endswith(f".SinkC.{field}")]
            if len(matches) != 1:
                raise ValueError(f"SinkC MEM_DIRECT {field}: expected one leaf binding, got {matches}")
            signal = dut.GetInternalSignal(matches[0], use_vpi=False)
            if signal is None or (signal.mWidth or 1) != width:
                raise ValueError(f"SinkC MEM_DIRECT {matches[0]}: expected {width}-bit handle")
            handles.append(signal)
        self._handles = tuple(handles)

    def capture(self):
        low, high, low_valid, high_valid, descriptor, clear_valid, clear_slot = (
            handle.value for handle in self._handles
        )
        return Slot2Observation(
            (low, high), (bool(low_valid), bool(high_valid)), bool(descriptor),
            clear_slot if clear_valid else None,
        )


class SinkCMonitor(SamplingMonitor):
    """Lossless rising-edge subscription with explicit companion phases."""

    def __init__(self, ports, clock, slot2=None):
        self._ports = ports
        self._clock = clock
        self._slot2 = slot2
        super().__init__(RisingEdge(clock), capture=lambda event: self._capture(),
                         delivery="lossless", capacity=2)

    def _capture(self):
        return self._ports.capture(), self._slot2.capture() if self._slot2 is not None else None

    async def falling(self):
        return await FallingEdge(self._clock)

    async def settled(self):
        event = await CombStable()
        pins, slot2 = self._capture()
        return event, pins, slot2

    async def edge(self, cycle, falling, pre_event, pre, slot2_pre):
        # The passive subscription captures before any subsequent input drive.
        rise = await RisingEdge(self._clock)
        transfer = await self.recv()
        post, slot2_post = transfer.value
        if (pre_event.tick != falling.tick or rise.tick != falling.tick + 1 or
                transfer.event.tick != rise.tick or transfer.event.phase != rise.phase or
                pre["clock"] != 0 or post["clock"] != 1):
            raise AssertionError(f"edge {cycle}: phase mismatch (fall={falling}, pre={pre_event}, "
                                 f"rise={rise}, sample={transfer.event})")
        return rise, Edge(cycle, pre, post, slot2_pre=slot2_pre, slot2_post=slot2_post)
