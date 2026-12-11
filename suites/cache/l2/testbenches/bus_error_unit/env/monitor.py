"""Freeze the complete actual boundary synchronously in the selected phase."""

from .bundle import REPORT_SOURCES
from .ledger import cov


class PortMonitor:
    def __init__(self, bundle, native_clock):
        self._bundle = bundle
        self._native_clock = native_clock
        self._tick = 0
        self._closed = False

    def half_tick(self):
        """Physical XClock position, distinct from the coverage sample index."""
        return self._native_clock.GetHalfTick()

    def capture(self, phase, epoch, edge, request, *, half_tick, readback=False):
        if self._closed:
            raise RuntimeError("monitor already closed")
        before = self.half_tick()
        p = self._bundle.sample()
        after = self.half_tick()
        level = int(phase is cov.Phase.E_PLUS)
        if (before, after, p["clock"]) != (half_tick, half_tick, level):
            raise RuntimeError(f"{phase.value} capture at half-ticks {before}/{after}, "
                               f"clock={p['clock']}; expected {half_tick}, clock={level}")
        self._tick += 1
        a = cov.A(**{field: p[f"a.{field}"] for field in cov.A.__dataclass_fields__})
        d = cov.D(**{field: p[f"d.{field}"] for field in cov.D.__dataclass_fields__})
        reports = tuple(cov.Report(p[f"{s}.valid"], p[f"{s}.bits"]) for s in REPORT_SOURCES)
        # Preserve an unconsumed readback attempt as E- so its real handshake
        # discrepancy reaches the checker. READBACK denotes actual delivery.
        if readback and request is not None and a.opcode == 4 and a.valid and a.ready and d.valid and d.ready:
            phase = cov.Phase.READBACK
        return cov.Snapshot(phase, self._tick, epoch, edge, p["reset"], a, d, reports,
                            p["irq_global"], p["irq_local"], request, half_tick=half_tick)

    def close(self):
        self._closed = True
