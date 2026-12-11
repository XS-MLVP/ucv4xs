"""Native clock integration for the generated Picker package."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class NativeClockBackend(XCommClockBackend):
    def _convert_native_result(self, result):
        # Picker's DUT SWIG module can register a different SwigPyIterator
        # than the bundled xspcomm module. Use the hit vector's indexed API,
        # keeping the SDK's conversion, dispatch and clock ownership intact.
        hits = result.hits
        return super()._convert_native_result(SimpleNamespace(
            advanced_ticks=result.advanced_ticks,
            stopped_phase=result.stopped_phase,
            stop_reason=result.stop_reason,
            hits=tuple(hits[index] for index in range(len(hits))),
            IsPhaseBarrier=result.IsPhaseBarrier,
        ))
