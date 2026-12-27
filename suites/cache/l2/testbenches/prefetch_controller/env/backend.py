"""Adapt Picker's native result vector to the Toffee clock backend."""

from toffee import XCommClockBackend


class _IndexedRunResult:
    def __init__(self, native):
        self._native = native

    @property
    def hits(self):
        # Vector iteration reached the DUT SWIG extension's __next__ and aborted.
        # Indexing keeps reads in the vector's own binding.
        hits = self._native.hits
        return tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, name):
        return getattr(self._native, name)


class PrefetchClockBackend(XCommClockBackend):
    def _convert_native_result(self, native, *args, **kwargs):
        return super()._convert_native_result(_IndexedRunResult(native), *args, **kwargs)
