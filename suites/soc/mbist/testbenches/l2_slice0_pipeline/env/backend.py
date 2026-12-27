"""Bridge this Picker package's SWIG hit vector to the Toffee clock backend."""

from types import SimpleNamespace

from toffee import XCommClockBackend


class LeafClockBackend(XCommClockBackend):
    def _convert_native_result(self, result):
        # Picker and xspcomm both export SWIG iterators. Iterating this
        # package's native hit vector can call the Picker module's __next__ and
        # abort. The typed vector's indexing API keeps dispatch in xspcomm.
        # Stepping, trigger registration and conversion remain with the Toffee
        # backend.
        hits = result.hits
        return super()._convert_native_result(
            SimpleNamespace(
                advanced_ticks=result.advanced_ticks,
                stopped_phase=result.stopped_phase,
                stop_reason=result.stop_reason,
                hits=tuple(hits[index] for index in range(len(hits))),
                IsPhaseBarrier=result.IsPhaseBarrier,
            )
        )


__all__ = ["LeafClockBackend"]
