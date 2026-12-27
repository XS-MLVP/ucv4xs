"""Adapt the registered Picker package's SWIG hit vector to Toffee."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class RxrspClockBackend(XCommClockBackend):
    def _convert_native_result(self, native_result):
        # The generated DUT iterator wrapper aborts when iterating xspcomm's
        # hit vector. Use the vector's own indexed access and let Toffee
        # interpret the complete result, including its stop reason and phase.
        hits = native_result.hits
        return super()._convert_native_result(SimpleNamespace(
            hits=(hits[index] for index in range(len(hits))),
            advanced_ticks=native_result.advanced_ticks,
            stopped_phase=native_result.stopped_phase,
            stop_reason=native_result.stop_reason,
            IsPhaseBarrier=native_result.IsPhaseBarrier,
        ))
