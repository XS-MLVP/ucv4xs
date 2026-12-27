"""Native clock integration for the generated Picker package."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class NativeClockBackend(XCommClockBackend):
    """Keep Picker's clock SDK conversion compatible with the bundled xspcomm."""

    def _convert_native_result(self, result):
        hits = result.hits
        return super()._convert_native_result(SimpleNamespace(
            advanced_ticks=result.advanced_ticks,
            stopped_phase=result.stopped_phase,
            stop_reason=result.stop_reason,
            hits=tuple(hits[index] for index in range(len(hits))),
            IsPhaseBarrier=result.IsPhaseBarrier,
        ))
