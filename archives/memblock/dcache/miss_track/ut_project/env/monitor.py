"""Rising-edge snapshot monitor for the real MissTrack DUT."""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from transactions import CycleInput, CycleSnapshot


class MissTrackMonitor(SamplingMonitor):
    """Lossless SamplingMonitor capturing all ports at the rising edge.

    The capture callback executes synchronously at the contract sampling phase
    and reads only immutable snapshot values (all inputs plus io_spec_0..2).
    """

    def __init__(self, bundle, *, capacity: int = 64):
        self.bundle = bundle
        super().__init__(
            RisingEdge(bundle.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> CycleSnapshot:
        b = self.bundle
        inputs = CycleInput(
            reset=b.reset.value,
            clear=b.clear.value,
            s0_valid=tuple(
                b.loads[lane].s0.valid.value for lane in range(3)
            ),
            s0_vaddr=tuple(
                b.loads[lane].s0.vaddr.value for lane in range(3)
            ),
            s2_valid=tuple(
                b.loads[lane].s2.valid.value for lane in range(3)
            ),
            s2_vaddr=tuple(
                b.loads[lane].s2.bits.vaddr.value for lane in range(3)
            ),
            s2_way=tuple(
                b.loads[lane].s2.bits.way.value for lane in range(3)
            ),
            install_valid=b.install.valid.value,
            install_vaddr=b.install.bits.vaddr.value,
            install_way=b.install.bits.way.value,
            invalidate_valid=b.invalidate.valid.value,
            invalidate_idx=b.invalidate.bits.idx.value,
            invalidate_way=b.invalidate.bits.way.value,
        )
        spec = tuple(b.spec[lane].value for lane in range(3))
        phase = getattr(event, "phase", None)
        return CycleSnapshot(
            inputs=inputs,
            spec=spec,
            tick=getattr(event, "tick", None),
            phase=str(phase) if phase is not None else None,
        )
