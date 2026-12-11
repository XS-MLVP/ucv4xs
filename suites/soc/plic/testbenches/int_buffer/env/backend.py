"""Adapt native hit access for the deployed XComm SWIG binding."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    """Expose Python hits while forwarding the native result's metadata."""

    def __init__(self, native_result):
        self._native_result = native_result
        hits = native_result.hits
        # Keep the vector alive through conversion: indexed hits may borrow it.
        self._native_hits = hits
        self.hits = tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, name):
        # Includes advanced_ticks, stopped_phase, stop_reason and IsPhaseBarrier.
        return getattr(self._native_result, name)


class IntBufferClockBackend(XCommClockBackend):
    """Use vector indexing to avoid the deployed cross-module SWIG iterator."""

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))
