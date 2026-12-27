"""Adapt the Picker package's SWIG hit-vector representation to Toffee."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class PickerClockBackend(XCommClockBackend):
    def _convert_native_result(self, result):
        # The DUT and its bundled xspcomm both register SwigPyIterator. The
        # installed Picker wrapper can dispatch hit iteration to the DUT SWIG
        # module, which aborts on the xspcomm vector. Indexed access uses the
        # native hit vector's own wrapper. Keep the SDK's trigger conversion
        # and clock ownership, and leave the generated package untouched.
        vector = result.hits
        indexed = SimpleNamespace(
            hits=tuple(vector[i] for i in range(len(vector))),
            advanced_ticks=result.advanced_ticks,
            stopped_phase=result.stopped_phase,
            stop_reason=result.stop_reason,
            IsPhaseBarrier=result.IsPhaseBarrier,
        )
        return super()._convert_native_result(indexed)
