"""Bridge the registered Picker package's SWIG hit-vector ABI to Toffee."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class SliceClockBackend(XCommClockBackend):
    def _convert_native_result(self, native_result):
        # The DUT and xspcomm SWIG wrappers register a shared iterator class.
        # Iterating XBackendHitVector via that class aborts in this Picker export
        # (results/20261209T110250Z-545ff363/stderr.log). Indexed access uses
        # XBackendHitVector's own wrapper. Toffee still interprets all events
        # and remains the sole clock scheduler.
        hits = native_result.hits
        return super()._convert_native_result(SimpleNamespace(
            hits=(hits[index] for index in range(len(hits))),
            advanced_ticks=native_result.advanced_ticks,
            stopped_phase=native_result.stopped_phase,
            stop_reason=native_result.stop_reason,
            IsPhaseBarrier=native_result.IsPhaseBarrier,
        ))
