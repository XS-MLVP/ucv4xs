"""Bridge the registered Picker package's SWIG hit-vector ABI to Toffee."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class SliceClockBackend(XCommClockBackend):
    def _convert_native_result(self, native_result):
        # The DUT and xspcomm SWIG wrappers register a shared iterator class.
        # Iterating XBackendHitVector through that class can abort this Picker
        # export. Indexed access uses the hit vector's own wrapper while Toffee
        # still owns event conversion and remains the sole clock scheduler.
        hits = native_result.hits
        return super()._convert_native_result(SimpleNamespace(
            hits=(hits[index] for index in range(len(hits))),
            advanced_ticks=native_result.advanced_ticks,
            stopped_phase=native_result.stopped_phase,
            stop_reason=native_result.stop_reason,
            IsPhaseBarrier=native_result.IsPhaseBarrier,
        ))
