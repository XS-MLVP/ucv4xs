"""Freeze every DUT channel at the observation phase."""

from types import MappingProxyType

from toffee import RisingEdge, SamplingMonitor

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import COMMAND, LANES, LANE_FIELDS, MbistCoverage, snapshot
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.model import Completion
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, LaneSignals, Observation, Snapshot

from .bundle import MbistBundle


def _decode(frame):
    lanes = tuple(
        LaneSignals(lane, *(frame[f"toSRAM_{lane}_{field}"] for field in LANE_FIELDS))
        for lane in LANES
    )
    return Snapshot(frame["clock"], frame["reset"],
                    Command(*(frame[name] for name in COMMAND)),
                    frame["mbist_ack"], frame["mbist_outdata"], lanes)


class MbistMonitor:
    """Collect pre/post and inter-edge pairs from one native instance.

    SamplingMonitor freezes the post-edge frame. The agent also takes a
    pre-edge frame and separate stable inter-edge frames through capture().
    """

    def __init__(self, dut, clock, *, capture):
        self._dut = dut
        self._coverage = MbistCoverage(capture=capture)
        self._events = 0
        self._edges = 0
        self.rising = SamplingMonitor(RisingEdge(clock), capture=self.capture)

    def capture_native_identity(self):
        """Read the actual native XPort inventory without driving or advancing it."""
        port = self._dut.GetXPort()
        names = tuple(port.GetKeys())
        if len(set(names)) != len(names) or len(names) != port.PortCount():
            raise ValueError("Inconsistent native XPort inventory")

        layout = {}
        values = {}
        addresses = set()
        for name in names:
            pin = port.Get(name)
            if pin.CSelf() != getattr(self._dut, name).CSelf():
                raise ValueError(f"{name}: XPort and public pin refer to different XData")
            address = self._dut.dut.NativeSignalAddr(name)
            if not address or address in addresses:
                raise ValueError(f"{name}: missing or aliased native signal address")
            addresses.add(address)

            directions = (pin.IsInIO(), pin.IsOutIO(), pin.IsBiIO())
            if directions not in ((True, False, False), (False, True, False)):
                raise ValueError(f"{name}: unexpected native direction flags {directions}")
            direction = "input" if directions[0] else "output"
            layout[name] = (direction, pin.W() or 1)
            values[name] = int(pin.value)
        return MappingProxyType(layout), MappingProxyType(values)

    def record_checked_identity(self, layout, lane_peers):
        """Sample CP-IDENTITY after independent interface and provenance checks."""
        self._coverage.observe_identity(layout, lane_peers)

    def capture(self, event=None):
        return MappingProxyType(snapshot(self._dut))

    def pair(self, before, after, phase):
        rising = (before["clock"], after["clock"]) == (0, 1)
        return Observation(self._events + 1, self._edges + rising, phase,
                           _decode(before), _decode(after))

    def record(self, observation, before, after, eligible):
        rising = observation.edge_index == self._edges + 1
        self._coverage.observe(before, after, rising=rising, eligible=eligible)
        self._events = observation.index
        self._edges = observation.edge_index

    def finish(self):
        return Completion(self._events, self._edges)


def loaded_signal_config(dut):
    """Resolve the signal configuration of the simulator attached to this fixture."""
    from pathlib import Path
    return Path(dut.dut.GetXSignalCFGPath()).resolve()
